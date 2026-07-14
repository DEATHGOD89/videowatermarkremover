
import cv2
import numpy as np


class MaskGenerator:

    @staticmethod
    def from_position(frame_shape: tuple, position: dict[str, int]) -> np.ndarray:
        mask = np.zeros(frame_shape[:2], dtype=np.uint8)
        x, y = position['x'], position['y']
        w, h = position['width'], position['height']
        mask[y:y + h, x:x + w] = 255
        return mask

    @staticmethod
    def from_color_range(
        frame: np.ndarray,
        lower: list[int],
        upper: list[int]
    ) -> np.ndarray:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        lower = np.array(lower, dtype=np.uint8)
        upper = np.array(upper, dtype=np.uint8)
        mask = cv2.inRange(hsv, lower, upper)
        kernel = np.ones((3, 3), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        return mask

    @staticmethod
    def from_template(
        frame: np.ndarray,
        template: np.ndarray,
        threshold: float = 0.8
    ) -> np.ndarray:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        templ_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
        result = cv2.matchTemplate(gray, templ_gray, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= threshold)
        mask = np.zeros(gray.shape, dtype=np.uint8)
        for pt in zip(*locations[::-1]):
            mask[pt[1]:pt[1] + templ_gray.shape[0],
                 pt[0]:pt[0] + templ_gray.shape[1]] = 255
        return mask

    @staticmethod
    def dilate_mask(mask: np.ndarray, kernel_size: int = 5, iterations: int = 1) -> np.ndarray:
        kernel = np.ones((kernel_size, kernel_size), np.uint8)
        return cv2.dilate(mask, kernel, iterations=iterations)

    @staticmethod
    def erode_mask(mask: np.ndarray, kernel_size: int = 3, iterations: int = 1) -> np.ndarray:
        kernel = np.ones((kernel_size, kernel_size), np.uint8)
        return cv2.erode(mask, kernel, iterations=iterations)

    @staticmethod
    def smooth_mask(mask: np.ndarray, kernel_size: int = 5) -> np.ndarray:
        return cv2.GaussianBlur(mask, (kernel_size, kernel_size), 0)
