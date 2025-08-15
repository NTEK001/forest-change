from glob import glob
import os
from typing import Tuple


class PathFinder:
    def __init__(self, root_dir):
        super().__init__()
        self.root_dir = root_dir


    def get_regions_dir(self,root_data_dir: str) -> list:
        root_dir = [items for items in os.listdir(root_data_dir) if not items.startswith('.')]
        return root_dir

    def get_region_patches_dir(self,root_dir:str ,regions_list: list) -> list:
        dirs_list = []
        for item in regions_list:
            temp_list = []
            for x in os.listdir(os.path.join(root_dir, item)):
                if x.startswith('.'):
                    continue
                else:
                    temp_list.append(os.path.join(root_dir, item, x))
            temp_list.sort()
            dirs_list.append(temp_list)

        return dirs_list

    def get_spatial_patch_dir(self,patches_list: list) -> list:
        spatial_list = []
        for patches in patches_list:
            for spatial_dirs in patches:
                temp_list = []
                for spatial_dir in os.listdir(spatial_dirs):
                    if spatial_dir.endswith('.DS_Store'):
                        continue
                    if spatial_dir.endswith('.tif'):
                        continue
                    else:
                        temp_list.append(os.path.join(spatial_dirs,spatial_dir))
                if not temp_list:
                    continue
                else:
                    temp_list.sort()
                    spatial_list.append(temp_list)
        return spatial_list

    def get_masks_list(self) -> list:
        regions = self.get_regions_dir(self.root_dir)
        regions.sort()
        region_patches = self.get_region_patches_dir(self.root_dir, regions)
        region_patches.sort()

        masks_list = []
        for patches in region_patches:
            for masks in patches:
                for mask in os.listdir(masks):
                    if mask.endswith('.tif'):
                        masks_list.append(os.path.join(masks,mask))
                    else:
                        continue
        return masks_list


    def get_tif_images(self,spatial_list: list) -> list:
        list_images = []
        for items in spatial_list:
            temp_list_2 = []
            for item in items:
                temp_list_1 = []
                for image in glob(f'{item}/*B[2-4].TIF'):
                    temp_list_1.append(image)
                temp_list_1.sort()
                temp_list_2.append(temp_list_1)
            temp_list_2.sort()
            list_images.append(temp_list_2)
        return list_images

    def get_image_paths(self) -> Tuple[:list, list]:
        """
        :param root_dir: path to the root directory
        :return: List[[tif_images_dir], [Mask_dir]]
        """
        regions = self.get_regions_dir(self.root_dir)
        regions.sort()
        region_patches = self.get_region_patches_dir(self.root_dir, regions)
        region_patches.sort()
        spatial_patches = self.get_spatial_patch_dir(region_patches)
        tif_images = self.get_tif_images(spatial_patches)
        return tif_images

    def get_image_pairs(self,image_paths: list) -> list:
        all_pairs = []

        # Iterate through each location group in the main list
        for location_group in image_paths:
            # The first item is the list of paths for date 1
            paths_date1 = location_group[0]
            # The second item is the list of paths for date 2
            paths_date2 = location_group[1]

            all_pairs.extend([list(zip(paths_date1, paths_date2))])

        return all_pairs