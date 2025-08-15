import numpy as np
import os
from PIL import Image
from tqdm import tqdm
import tifffile

from image_information import ImageInformation

class BandStacking():
    def __init__(self):
        super().__init__()

    def list_tiled_data_dir(self, folder_path: str):
        """List all the folders present in dir."""
        all_entries = os.listdir(folder_path)
        dirs = [f for f in all_entries if not f.startswith('.') and os.path.isdir(os.path.join(folder_path, f))]
        return dirs

    def normalize_image(self,image):
        """Normalizes a multi-band image to the [0, 1] range per band."""
        normalized_image = np.zeros_like(image, dtype=np.float32)
        for i in range(image.shape[2]):  # Iterate over each band
            band = image[:, :, i]
            min_val = band.min()
            max_val = band.max()
            if max_val > min_val:
                normalized_image[:, :, i] = (band - min_val) / (max_val - min_val)
        return normalized_image

    def image_stacking(self,root_folder_path: str , output_path: str,dir_list: list):

        counts = ImageInformation.read_file(f'{output_path}/count.txt')
        # Check for Total Number of images Present
        image_count = counts[0]
        total_image = 0

        images_in_single_dir = len([item for item in os.listdir(os.path.join(root_folder_path, dir_list[1] + '/B2'))])
        print(images_in_single_dir)

        count = 0
        for x in tqdm(range(0, images_in_single_dir)):
            np_img_array_a = []
            np_img_array_b = []

            for y in range(4,1,-1):
                temp_image_1 = Image.open(os.path.join(root_folder_path, dir_list[1] +f'/B{y}/patch_{x}.tif'))
                temp_image_array_1 = np.array(temp_image_1).astype(np.float32)
                np_img_array_a.append(temp_image_array_1)

                temp_image_2 = Image.open(os.path.join(root_folder_path, dir_list[2] + f'/B{y}/patch_{x}.tif'))
                temp_image_array_2= np.array(temp_image_2).astype(np.float32)
                np_img_array_b.append(temp_image_array_2)




            stacked_image_1 = np.stack(np_img_array_a, axis=-1)
            stacked_image_1 = self.normalize_image(stacked_image_1)
            stacked_image_2 = np.stack(np_img_array_b, axis=-1)
            stacked_image_2 = self.normalize_image(stacked_image_2)

            tifffile.imwrite(f'{output_path}/images_A/patch_{image_count}.tif', stacked_image_1, compression='lzw')
            tifffile.imwrite(f'{output_path}/images_B/patch_{image_count}.tif', stacked_image_2, compression='lzw')
            image_count += 1
            count += 1

            del np_img_array_a, np_img_array_b, stacked_image_1, stacked_image_2
        ImageInformation.update_specific_count(f'{output_path}/count.txt', target_key='IMAGE_A_COUNT',
                                               increment=count)
        ImageInformation.update_specific_count(f'{output_path}/count.txt', target_key='IMAGE_B_COUNT',
                                               increment=count)
