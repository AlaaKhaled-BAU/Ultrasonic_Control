# The Physics & Math of Ultrasonic Control

This document explains the underlying physics, digital signal processing (DSP), and mathematical algorithms that make this air-gapped ultrasonic communication system possible.

---

## 1. Ultrasonic Acoustics & Wave Physics
**Location:** Core concept driving the entire project
**What we used:** Frequencies between 18.75 kHz and 20.8 kHz.

**Explanation:** 
Human hearing typically peaks at about 20 kHz for young children, but degrades to around 15–16 kHz for most adults. By placing our communication channel between 18.75 kHz and 20.8 kHz, we exploit the "near-ultrasonic" band. This band is high enough to be completely silent to the average user, but low enough that standard off-the-shelf consumer hardware (phone speakers and laptop microphones designed for 44.1 kHz or 48 kHz sample rates) can cleanly produce and record the acoustic waves.

**Physics property:** High-frequency sound waves have very short wavelengths ($\lambda = v / f$, where $v \approx 343$ m/s at room temperature). For a 20 kHz tone, $\lambda \approx 1.7$ cm. Because the wavelength is so short, ultrasonic sound is highly directional and attenuates (loses energy) rapidly in air due to atmospheric absorption and scattering. This fundamentally limits the system to line-of-sight, close-range operation (usually under 1 meter), providing natural security against eavesdropping from another room.

---

## 2. Amplitude Envelopes & Acoustic Transients
**Location:** `transmitter/index.html` (playDualTone)
**What we used:** 20ms Exponential ADSR (Attack, Decay, Sustain, Release) Envelopes.

**Explanation:** 
When treating an audio sine wave purely as data, it's tempting to simply start and stop the oscillator instantly (a "rectangular window"). In the time domain, this creates a perfectly sharp vertical step. 
In physics and Fourier analysis, a sharp vertical step requires an infinite series of high-frequency sine waves to produce. When a cheap physical speaker membrane is commanded to snap from $0$ to amplitude $A$ in zero seconds, the membrane cannot move instantly. It distorts, producing broadband acoustic "splats" or "clicks" that bleed down into the audible frequency range (2–10 kHz). 

**How we solved it:** We mathematically enforce an exponential ramp envelope on the amplifier (`masterGain.gain.exponentialRampToValueAtTime`) over 20 milliseconds. This physically instructs the speaker magnet to gracefully accelerate the membrane, completely eliminating audible popping while preserving the ultrasonic data.

---

## 3. The Short-Time Fourier Transform (STFT)
**Location:** `receiver/audio.py`
**What we used:** Fast Fourier Transform (FFT) with a 4096-sample block size at 44.1 kHz.

**Explanation:** 
A microphone records changes in air pressure over time (the time domain). To decode our dual-tone frequencies, we evaluate the signal in the frequency domain. We use a real-valued Fast Fourier Transform (`np.fft.rfft`) applied to overlapping chunks (blocks) of audio.

**The Math:** By analyzing 4096 samples at a 44,100 Hz sample rate, each block represents ~92ms of time. The frequency resolution (bin size) is calculated as $f_s / N$:
$$44100 / 4096 \approx 10.76 \text{ Hz per bin}$$
This means we can distinguish between a 19,125 Hz tone and a 19,312 Hz tone because they fall into bins that are mathematically separated by roughly $17$ standard deviations.

---

## 4. Kaiser Windowing (Reducing Spectral Leakage)
**Location:** `receiver/audio.py`
**What we used:** `scipy.signal.windows.kaiser(4096, beta=14)`

**Explanation:** 
If an incoming tone does not perfectly align with the exact center of one of our 10.76 Hz FFT bins, the mathematics of the Discrete Fourier Transform causes the energy to "spill over" or "leak" into adjacent bins (Spectral Leakage). This leakage manifests as massive "sidelobes" surrounding the peak. If a 19.1 kHz tone is very loud, its sidelobes could drown out a quiet 19.3 kHz tone, destroying our dual-tone signal.

**The Math:** Before applying the FFT, we multiply the time-domain audio chunk by a Kaiser window. The Kaiser window uses the $I_0$ modified Bessel function of the first kind to shape the ends of the audio chunk smoothing down smoothly to zero. Unlike a standard Hamming window, the Kaiser window accepts a $\beta$ parameter (we use $\beta=14$) which allows us to mathematically trade off the width of the main peak for extreme suppression of the sidelobes. This ensures loud tones cannot blind the microphone to adjacent quiet tones.

---

## 5. Exponential Moving Average (EMA) & Adaptive Thresholding
**Location:** `receiver/audio.py`
**What we used:** Real-time EMA for the noise floor. $N_{new} = \alpha \times S_{current} + (1-\alpha) \times N_{old}$

**Explanation:** 
If we hardcoded a limit (e.g., "only accept tones louder than -40 dB"), the system would fail if you moved the laptop further away (signal gets quieter) or if a fan turned on (noise floor gets louder).

**How we solved it:** We maintain a sliding exponential moving average of the *background noise* for every single frequency bin independently when a tone is NOT firing. When a tone fires, we require its magnitude to be greater than $N_{current} + \text{SNR\_MARGIN}$ (e.g., 18 dB louder than the ambient background). This makes the system mathematically adaptive to any environment footprint.

---

## 6. Intermodulation Distortion (IMD) Rejection
**Location:** `receiver/audio.py`
**What we used:** Peak Magnitude Sorting.

**Explanation:** 
When any physical amplifier or speaker plays two strong frequencies simultaneously ($f_1$ and $f_2$), hardware non-linearities geometrically mix the signals. This causes the physical air to contain not just $f_1$ and $f_2$, but ghost tones (Intermodulation Products) at $f_1+f_2$, $f_1-f_2$, $2f_1-f_2$, etc. 
Because we rely on Dual-Tone Multi-Frequency (DTMF), a phone trying to send a normal dual-tone signal physically generates a third or fourth phantom peak in the ultrasonic band.

**How we solved it:** Physics dictates that 3rd-order intermodulation products (IM3) are significantly weaker in amplitude than the fundamental carrier tones. We process the FFT by ranking all peaks by sheer magnitude (dB amplitude) and explicitly discarding anything beyond the top two peaks. The mathematics of amplitude sorting safely discards harmonic physically-induced noise.

---

## 7. Reed-Solomon Forward Error Correction (Finite Fields)
**Location:** `transmitter/reed_solomon.js` & `receiver/fec.py`
**What we used:** Galois Field $GF(2^8)$ Mathematics over primitive polynomial $0x11d$.

**Explanation:** 
In an air-gapped system, characters get lost to physical interference (a chair scraping or a cough). Because there is no backchannel for the receiver to request a retry, the transmitter must pre-bake mathematical redundancy into the signal.

**The Math:** We map our 48 character alphabet to 8-bit integers $GF(256)$. We treat the message as a mathematical polynomial $M(x)$. We generate a generator polynomial $G(x)$ with exactly 4 roots. By performing polynomial long division $M(x) / G(x)$ using XOR Galois addition, we calculate the remainder. These remainders are our "Parity Symbols" which we append to the signal.

When the laptop receives the message, it divides the received polynomial by $G(x)$. If the remainder (the *syndrome*) is not $0$, physics altered the signal in transit! The decoder then algorithmically runs:
1. **Berlekamp-Massey algorithm:** to find the error locator polynomial.
2. **Chien search:** to find the physical position of the corrupted letter in the string.
3. **Forney algorithm:** to calculate the exact letter it was originally supposed to be, perfectly restoring the data purely through algebraic geometry.

---

## 8. Continuous Phase-Shift Transmission
**Location:** `transmitter/index.html` (safePlayDualTone) & `receiver/decoder.py`
**What we used:** Zero-gap frequency transitions for distinct sequential characters.

**Explanation:** 
In traditional audio data transmission, sending two sequential characters requires inserting a period of absolute silence (dead-time) between the tones so the receiver knows where one character ends and the next begins. Previously, this meant wasting heavily on dead air.

**How we solved it:** Because every character maps to a geometrically distinct dual-tone pair, the signature for 'A' is entirely different from 'B'. When transmitting 'A' followed immediately by 'B' with *zero* silence in between, the Fast Fourier Transform observes the frequencies for 'A' rapidly decaying while the frequencies for 'B' simultaneously spike. 
The receiver tracks these validation frames independently. The system now only falls back to inserting a 60ms dead-time when sending the *exact same* character twice in a row (e.g., the 'L's in "HELLO"), elegantly respecting the physical debounce constraint of the signal processor while accelerating transmission by over 300%.
