"""Voix du contrôleur de Lac-Morne. Utiliser generer.sh pour le rendu CPU hors ligne."""
import argparse
from pathlib import Path
import random
import subprocess

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parent
VOICE = ROOT / "Controleur"
MODEL = Path.home() / "Modeles/voix/chatterbox-mtl-v3"
LINE = "Sylve quatre, ici contrôle Lac-Morne. Revenez vous poser, piste dégagée."
SEED = 4172
SR = 48000
PARAMS = dict(language_id="fr", exaggeration=0.35, cfg_weight=0.5,
              temperature=0.72, repetition_penalty=1.2, min_p=0.05, top_p=1.0)


def load_model():
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    return ChatterboxMultilingualTTS.from_local(MODEL, device="cpu", t3_model="v3")


def synth(model, text):
    import torch
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    x = model.generate(text, **PARAMS).numpy().flatten()
    return np.rint(x * (27000 / np.max(np.abs(x)))).astype(np.int16)


def samples(seconds):
    return round(SR * seconds)


def rms(x):
    return np.sqrt(np.mean(x*x) + 1e-15)


def band(x, low, high, order=3):
    return signal.sosfilt(signal.butter(order, [low, high], 'bandpass',
                                       fs=SR, output='sos'), x)


def hiss(rng, size, low=300, high=4200):
    # Approximation de bruit rose, puis bande du récepteur.
    pink = signal.lfilter([.049922, -.0959935, .0506127, -.0044088],
                          [1, -2.494956, 2.0172659, -.5221894], rng.normal(size=size))
    y = band(pink, low, high)
    return y / rms(y)


def compress(x):
    # Détection quadratique lissée sur 35 ms, rapport voisin de 3:1.
    env = signal.fftconvolve(x*x, np.ones(1680)/1680, mode='same')
    return x / (np.maximum(env, 0) + .001)**(1/3)


def radio(x):
    rng = np.random.default_rng(SEED)
    voice = compress(band(x, 390, 2850))
    voice = band(np.tanh(1.65*voice), 360, 2900)
    y = np.pad(voice * (.15/rms(voice)), (samples(.115), samples(.19)))
    y += .008 * hiss(rng, len(y))
    for start, level in [(0, .13), (len(y)-samples(.134), .18)]:
        t = np.arange(samples(.115))/SR
        pop = np.sin(2*np.pi*610*t)*np.exp(-t/.004)
        pop += hiss(rng, len(t), 530, 3600)*np.exp(-t/.024)
        y[start:start+len(t)] += level*pop
    for i in rng.integers(0, len(y)-480, size=round(len(y)/SR*3)):
        y[i:i+480] += .035*hiss(rng, 480)*np.exp(-np.arange(480)/75)
    return y


def loudness(x):
    import json
    result = subprocess.run(
        ['ffmpeg', '-hide_banner', '-nostdin', '-f', 'f32le', '-ar', str(SR),
         '-ac', '1', '-i', '-', '-af', 'loudnorm=I=-18:TP=-1.5:print_format=json',
         '-f', 'null', '-'], input=x.astype('<f4').tobytes(),
        stderr=subprocess.PIPE, check=True)
    return json.loads(result.stderr[result.stderr.rindex(b'{'):result.stderr.rindex(b'}')+1])


def master(x):
    # Gain global constant pour conserver les répétitions à l'échantillon près.
    gain = .13/rms(x)
    for _ in range(6):
        y = .79*np.tanh(x*gain/.79)
        pcm = np.rint(y*32768).astype(np.int16)
        stats = loudness(pcm/32768.)
        delta = -18 - float(stats['input_i'])
        if not np.isfinite(delta):
            raise ValueError("Signal trop court ou silencieux")
        if abs(delta) < .08 and float(stats['input_tp']) <= -1:
            return pcm
        gain *= 10**(delta/20)
    raise ValueError(f"Niveau hors cible : {stats}")


def fragment(x):
    x = x.copy()
    n = min(samples(.012), len(x)//2)
    if n:
        ramp = np.sin(np.linspace(0, np.pi/2, n))**2
        x[:n] *= ramp
        x[-n:] *= ramp[::-1]
    return x


def murmur(x):
    rng = np.random.default_rng(SEED)
    # Fragments en amorce, puis retour de la syllabe précédente dans les pauses.
    parts = [np.zeros(samples(.14))]
    cuts = [(0, .47, 1), (.39, .46, 1), (.60, .29, 2)]
    for (pos, duration, copies), end in zip(cuts, [.39, .60, 1.]):
        a = round(pos*len(x))
        f = fragment(x[a:a+samples(duration)])
        for i in range(copies):
            parts.extend([f*(.52+.18*i), np.zeros(samples(.065))])
        # La phrase source reste entière entre les reprises.
        b = round(end*len(x))
        parts.append(fragment(x[a:b]))
    y = signal.resample_poly(np.concatenate(parts), 107, 100)
    y = compress(band(y, 175, 3400))
    # Vocodeur à bruit. Les enveloppes de la prise modulent 18 bandes de souffle.
    air = rng.normal(size=len(y))
    breath = np.zeros_like(y)
    edges = np.geomspace(180, 4200, 19)
    for lo, hi in zip(edges, edges[1:]):
        carrier = band(air, lo, hi)
        energy = signal.fftconvolve(band(y, lo, hi)**2, np.ones(960)/960, mode='same')
        breath += carrier/rms(carrier)*np.sqrt(np.maximum(energy, 0))
    direct = .13*y/rms(y) + .09*breath/rms(breath)
    # Réflexions précoces et queue diffuse courte, plus sombre.
    ir = np.zeros(samples(.52))
    for delay, level in [(.013, .31), (.023, -.22), (.037, .19), (.049, .15)]:
        ir[samples(delay)] = level
    tail = band(rng.normal(size=len(ir)), 250, 3000)
    tail *= np.exp(-np.arange(len(ir))/samples(.093))
    tail[:samples(.034)] = 0
    ir += .46*tail/np.linalg.norm(tail)
    ir[0] = 1
    out = signal.fftconvolve(direct, ir)[:len(y)+samples(.32)]
    swell = np.linspace(0, 1, len(out))
    return out + (.003+.022*swell**2+.087*swell**12)*hiss(rng, len(out), 260, 5400)


def render(x, effect, loop=False):
    # Retirer seulement la fin silencieuse, en conservant 90 ms après la parole.
    active = np.flatnonzero(np.abs(x.astype(float)) > 100)
    if not len(active):
        raise ValueError("Prise silencieuse")
    x = x[:active[-1] + 2160]
    x = signal.resample_poly(x.astype(float)/32768, 2, 1)
    if effect == 'radio':
        x = radio(x)
        if loop:
            gap = .002*hiss(np.random.default_rng(SEED+1), samples(1.2))
            x = np.concatenate([gap, x, gap, x, gap])
    elif effect == 'murmure':
        x = murmur(x)
    return master(x)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('texte', nargs='?')
    parser.add_argument('sortie', nargs='?', type=Path)
    parser.add_argument('--effet', choices=['radio', 'murmure', 'aucun'], default='radio')
    parser.add_argument('--reconstruire', action='store_true', help='Recréer les deux montages depuis la prise conservée')
    args = parser.parse_args()
    if args.reconstruire:
        if args.texte or args.sortie:
            parser.error('--reconstruire se lance seul')
        x, rate = sf.read(VOICE/'prise.wav', dtype='int16')
        assert rate == 24000 and x.ndim == 1
        for name, effect in [('S_Tour', 'radio'), ('S_Murmure', 'murmure')]:
            sf.write(ROOT/f'{name}.wav', render(x, effect, loop=True), SR, subtype='PCM_16')
    else:
        if not (args.texte and args.texte.strip() and args.sortie and args.sortie.suffix.lower()=='.wav'):
            parser.error('Indiquer un texte et un fichier de sortie .wav')
        if args.sortie.resolve().is_relative_to(VOICE):
            parser.error('Le dossier Controleur est réservé aux sources figées')
        model = load_model()
        from chatterbox.mtl_tts import Conditionals
        model.conds = Conditionals.load(VOICE/'conds.pt')
        assert model.sr == 24000
        x = synth(model, args.texte)
        sf.write(args.sortie, render(x, args.effet), SR, subtype='PCM_16')


if __name__ == '__main__':
    main()
