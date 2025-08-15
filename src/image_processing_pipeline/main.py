import asyncio
import ctypes as ct
import os
from image_information import ImageInformation
from path_finder import PathFinder
from imageTiling import split_tiff_into_patches_batch, split_into_patches
from mask_geoprocessing import *
from band_stacking import BandStacking

root = '../../data'
output_root = '../../cropped_data_new'
image_information = ImageInformation()
path_finder = PathFinder(root_dir=root)

mask_images = path_finder.get_masks_list()
tif_images = path_finder.get_image_paths()
image_pair = path_finder.get_image_pairs(tif_images)

IMAGE_A_COUNT = 0
IMAGE_B_COUNT = 0
MASK_COUNT = 0

band_list = ['B2', 'B3', 'B4']

if not os.path.exists('../../cropped_data_new/count.txt'):
    file = open('../../cropped_data_new/count.txt', 'w+')
    file.write(f'IMAGE_A_COUNT: {IMAGE_A_COUNT}\nIMAGE_B_COUNT: {IMAGE_B_COUNT}\nMASK_COUNT: {MASK_COUNT}\n')
    file.close()

counts = image_information.read_file(file_path='../../cropped_data_new/count.txt')
IMAGE_A_COUNT = counts[0]
IMAGE_B_COUNT = counts[1]
MASK_COUNT = counts[2]

del_count = 0
files_dir = [filename for filename in os.listdir('../../cropped_data_new/images_A')]
for filename in files_dir:
    file_path = os.path.join('../../cropped_data_new/images_A', filename)

    if os.path.exists(file_path):
        os.remove(file_path)
        del_count += 1
files_dir = [filename for filename in os.listdir('../../cropped_data_new/images_B')]
for filename in files_dir:
    file_path = os.path.join('../../cropped_data_new/images_B', filename)

    if os.path.exists(file_path):
        os.remove(file_path)
        del_count += 1
files_dir = [filename for filename in os.listdir('../../cropped_data_new/Masks')]
for filename in files_dir:
    file_path = os.path.join('../../cropped_data_new/Masks', filename)

    if os.path.exists(file_path):
        os.remove(file_path)
        del_count += 1
print(f'deleted {del_count} files')

for x in range(len(image_pair)):
    target = get_image_info(image_pair[x][0][0])
    for pair, band in zip(image_pair[x], band_list):
        gdal_crop(pair[0], '../../cropped_data_new/temp/_temp_1.tif',
                                           target['bounds'], target['crs'])
        gdal_crop(pair[1], '../../cropped_data_new/temp/_temp_2.tif',
                                           target['bounds'], target['crs'])

        image_a_add = split_into_patches('../../cropped_data_new/temp/_temp_1.tif',
                                         f'../../cropped_data_new/temp/images_A/{band}',
                                         224,
                                         False,
                                         False,
                                         224, )

        image_b_add = split_into_patches('../../cropped_data_new/temp/_temp_2.tif',
                                         f'../../cropped_data_new/temp/images_B/{band}',
                                         224,
                                         False,
                                         False,
                                         224, )

    band_stacking = BandStacking()
    dirs = band_stacking.list_tiled_data_dir('../../cropped_data_new/temp')
    dirs.sort()
    band_stacking.image_stacking('../../cropped_data_new/temp', output_root, dirs)

tiles_per_mask = len(image_pair) // len(mask_images)
for i, mask in enumerate(mask_images):
    for j in range(tiles_per_mask):
        idx = i*tiles_per_mask + j
        dest_info = get_image_info(image_pair[idx][0][0])
        print(mask)
        reproject_tif_preserve_dimensions(mask, '../../cropped_data_new/temp/reproject_temp.tif', dest_info['crs'])

        gdal_crop('../../cropped_data_new/temp/reproject_temp.tif', '../../cropped_data_new/temp/_temp_mask.tif',
                  dest_info['bounds'], dest_info['crs'])

        os.remove('../../cropped_data_new/temp/reproject_temp.tif')

        mask_add = split_into_patches('../../cropped_data_new/temp/_temp_mask.tif',
                                      '../../cropped_data_new/Masks',
                                      224,
                                      True,
                                      False,
                                      224)

        print(f'no of mask created {mask_add}')
