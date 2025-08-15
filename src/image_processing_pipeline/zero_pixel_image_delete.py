import os
import numpy as np
import tifffile

def count_pixels(tif_path):
    """
    Count pixels in a TIFF image.

    Parameters:
      tif_path (str): Path to the TIFF file.

    Returns:
      tuple:
        - num_positions (int): H * W
        - num_values    (int): H * W * C (for single‐band C=1)
    """
    img = tifffile.imread(tif_path)
    shape = np.array(img.shape, dtype=int)

    if img.ndim == 2:
        H, W = shape
        C = 1
    elif img.ndim == 3:
        H, W, C = shape
    else:
        # unexpected dimensions
        raise ValueError(f"Unsupported image shape {img.shape}")

    num_positions = H * W
    num_values = H * W * C

    return num_values

dir_list = [item for item in os.listdir('../../cropped_data_new/Masks') if not item.startswith('.')]
for dlist in dir_list:
    image = tifffile.imread(os.path.join('../../cropped_data_new/Masks',dlist))
    np_image = np.array(image)
    if (np.sum(np_image == 0)) / count_pixels(os.path.join('../../cropped_data_new/Masks',dlist)) > 0.9:
        os.remove(os.path.join('../../cropped_data_new/images_A',dlist))
        os.remove(os.path.join('../../cropped_data_new/images_B',dlist))
        os.remove(os.path.join('../../cropped_data_new/Masks',dlist))
