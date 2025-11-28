import cv2
import numpy as np
from PIL import Image

def preprocess_image(pil_image):
    # Convert PIL to OpenCV format
    img_cv = np.array(pil_image)
    img_cv = cv2.cvtColor(img_cv, cv2.COLOR_RGB2BGR)

    # 1. Grayscale
    gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)

    # 2. Adaptive Thresholding (Great for removing shadows/noise in scanned docs)
    # This acts like a scanner filter, making text pop against the background
    processed = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
    )

    # Convert back to PIL for the AI model
    return Image.fromarray(processed)