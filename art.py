from pathlib import Path
import numpy as np
import qsimcirq
import cirq
from PIL import Image, ImageOps

BLOCK = 16     # pixels per circuit (one qubit per pixel)
SHOTS = 2    # measurements per circuit
SEED = 9

rng = np.random.default_rng(SEED)
simulator = qsimcirq.QSimSimulator()


def _to_gray_array(image, size=None) -> np.ndarray:
    """Open an image and return a 2D array with values from 0 to 1.

    size: optional (width, height) limit. The aspect ratio does not change.
    """
    img = Image.open(image)
    img = ImageOps.exif_transpose(img)  # apply camera rotation

    if img.mode in ("I", "F") or img.mode.startswith("I;16"):
        # 16-bit or 32-bit data: scale to the range 0 to 1
        arr = np.asarray(img, dtype=np.float64)
        lo, hi = arr.min(), arr.max()
        arr = (arr - lo) / (hi - lo) if hi > lo else np.zeros_like(arr)
    else:
        # put transparent areas on a white background
        if img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info:
            img = img.convert("RGBA")
            background = Image.new("RGBA", img.size, (255, 255, 255, 255))
            img = Image.alpha_composite(background, img)
        # "L" mode handles palette, CMYK, RGB and 1-bit images correctly
        arr = np.asarray(img.convert("L"), dtype=np.float64) / 255.0

    if size is not None:
        small = Image.fromarray(arr.astype(np.float32), mode="F")
        small.thumbnail(size)
        arr = np.asarray(small, dtype=np.float64)

    return np.clip(arr, 0.0, 1.0)


def _measure_values(values: np.ndarray) -> np.ndarray:
    """ encode brightness values as qubit rotations, entangle, then measure
    """
    
    qubits = cirq.LineQubit.range(len(values))
    circuit = cirq.Circuit()
    
    for q, v in zip(qubits, values):
        circuit.append(cirq.ry(np.pi * v).on(q))
        
    for a, b in zip(qubits, qubits[1:]):
        circuit.append(cirq.CNOT(a, b))
        
    circuit.append(cirq.measure(*qubits, key="m"))
    result = simulator.run(circuit, repetitions=SHOTS)
    
    return result.measurements["m"].mean(axis=0)


def quantum_art(seed_arr: np.ndarray) -> np.ndarray:
    """ Apply the quantum effect to a 2D array of values
    """
    seed_arr = np.asarray(seed_arr, dtype=np.float64)
    out = np.zeros_like(seed_arr)
    height, width = seed_arr.shape
    
    for y in range(height):
        for x in range(0, width, BLOCK):
            out[y, x:x + BLOCK] = _measure_values(seed_arr[y, x:x + BLOCK])
            
    return out


def quantum_block(image, size=None) -> Image.Image:
    """Apply the quantum effect to an image. Return a grayscale image.
    """
    out = quantum_art(_to_gray_array(image, size))
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))

def save(arr, name, scale=8) -> None:
    """ Converts array to image
    """
    
    img = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))
    img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
    img.save(name)
    
def main() -> None:
    seed_arr = _to_gray_array("_DSC0197.JPG", size=(1200, 800))
    art = quantum_art(seed_arr)

    save(art, "quantum_gray.png")

    rgb = np.stack([art, seed_arr, np.abs(art - seed_arr)], axis=-1)
    save(rgb, "quantum_color.png")


if __name__ == "__main__":
    main()
