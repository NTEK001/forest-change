import rasterio
from rasterio.errors import RasterioIOError
from typing import Tuple
import os
from pprint import pprint
import timeit


class ImageInformation:
    def __init__(self):
        super().__init__()

    @staticmethod
    def update_specific_count(file_path: str, target_key: str,
                              increment: int) -> None:
        """
        Reads counts from `file_path`, adds `increment` only to the count
        matching `target_key`, and writes all counts back to the file.

        file_path:    path to the counts file
        target_key:   one of "IMAGE_A_COUNT", "IMAGE_B_COUNT", "MASK_COUNT"
        increment:    integer to add to the specified count

        Raises:
            KeyError: if `target_key` is not found in the file.
        """
        # Read and parse all lines
        entries = []
        with open(file_path, 'r') as f:
            for line in f:
                if ':' not in line:
                    continue
                key, val = line.strip().split(':', 1)
                entries.append((key, int(val.strip())))

        # Update only the target key
        found = False
        updated_entries = []
        for key, val in entries:
            if key == target_key:
                found = True
                updated_entries.append((key, val + increment))
            else:
                updated_entries.append((key, val))

        if not found:
            raise KeyError(f"Key '{target_key}' not found in {file_path}")

        # Write back all entries, preserving original order
        with open(file_path, 'w') as f:
            for key, val in updated_entries:
                f.write(f"{key}: {val}\n")

    @staticmethod
    def read_file(file_path: str):
        entries = []
        with open(file_path, 'r') as f:
            for line in f:
                if ':' not in line:
                    continue
                key, val = line.strip().split(':', 1)
                entries.append(int(val.strip()))
        f.close()
        return entries

    def get_image_info(self, tiff_path: str) -> dict:
        """
        Get information about a TIFF image
        """
        with rasterio.open(tiff_path) as src:
            return {
                'bounds': src.bounds,
                'crs': src.crs,
                'transform': src.transform,
                'width': src.width,
                'height': src.height,
                'count': src.count,
                'dtype': src.dtypes[0]
            }

    @staticmethod
    def get_tiff_corners(tiff_path):
        """
        Gets the corner coordinates of a GeoTIFF file.

        Args:
            tiff_path (str): The path to the TIFF file.

        Returns:
            dict: A dictionary with the corner coordinates and the CRS,
                  or None if the file cannot be opened or is not a GeoTIFF.
        """
        try:
            with rasterio.open(tiff_path) as src:
                # The src.bounds attribute returns a BoundingBox object
                bounds = src.bounds

                # The CRS (Coordinate Reference System) is crucial for context
                crs = src.crs

                # Get the four corners in the order:
                # upper-left, upper-right, lower-right, lower-left
                # Note: The order might vary based on your needs.
                # A common representation is (xmin, ymin, xmax, ymax)
                # which corresponds to (bounds.left, bounds.bottom, bounds.right, bounds.top)

                corners = {
                    "upper_left": (bounds.left, bounds.top),
                    "upper_right": (bounds.right, bounds.top),
                    "lower_right": (bounds.right, bounds.bottom),
                    "lower_left": (bounds.left, bounds.bottom),
                    "crs": str(crs)  # Convert CRS object to string for printing
                }

                return corners

        except RasterioIOError:
            print(f"Error: Could not read the file at {tiff_path}.")
            print("It might not be a valid TIFF or GeoTIFF file.")
            return None
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
            return None

    def get_buffer_coordinates(self, buffer_percentage, coords: dict):
        """
        This function takes Upper_Left and Lower_Right Coordinates to get Coordinates which are some percentage from the boundary.

        :param buffer_percentage: Percentage the image will be cropped from the boundary.
        :param coords: Upper left and lower right coordinates
        :return: Tuple[float, float, float, float]
        """
        upper_left = coords['upper_left']
        lower_right = coords['lower_right']

        min_x = upper_left[0]
        max_x = lower_right[0]
        min_y = lower_right[1]  # Lower right has smaller y
        max_y = upper_left[1]  # Upper left has larger y

        # Calculate dimensions
        width = max_x - min_x
        height = max_y - min_y

        # Calculate buffer amounts
        buffer_x = width * (buffer_percentage / 100.0) / 2.0  # Divide by 2 since we apply to both sides
        buffer_y = height * (buffer_percentage / 100.0) / 2.0

        # Apply buffer (move boundaries inward)
        buffered_min_x = min_x + buffer_x
        buffered_max_x = max_x - buffer_x
        buffered_min_y = min_y + buffer_y
        buffered_max_y = max_y - buffer_y

        print(f"Original bounds: ({min_x}, {min_y}, {max_x}, {max_y})")
        print(f"Original dimensions: {width} x {height}")
        print(f"Buffer applied: {buffer_x:.2f} units in X, {buffer_y:.2f} units in Y")
        print(f"Buffered bounds: ({buffered_min_x}, {buffered_min_y}, {buffered_max_x}, {buffered_max_y})")
        print(f"New dimensions: {buffered_max_x - buffered_min_x} x {buffered_max_y - buffered_min_y}")

        return buffered_min_x, buffered_min_y, buffered_max_x, buffered_max_y

    def check_bounds_within_image(self, image_path: str, target_bounds: Tuple[float, float, float, float]) -> bool:
        """
        Check if the target bounds are within the image bounds
        """
        with rasterio.open(image_path) as src:
            img_bounds = src.bounds
            target_min_x, target_min_y, target_max_x, target_max_y = target_bounds

            within_bounds = (
                    target_min_x >= img_bounds.left and
                    target_min_y >= img_bounds.bottom and
                    target_max_x <= img_bounds.right and
                    target_max_y <= img_bounds.top
            )

            if not within_bounds:
                print(f"Warning: Target bounds extend outside image bounds")
                print(f"Image bounds: {img_bounds}")
                print(f"Target bounds: {target_bounds}")

            return within_bounds

    def crop_tiff_to_bounds(self, input_path: str, output_path: str,
                            target_bounds: Tuple[float, float, float, float]) -> None:
        t1 = timeit.default_timer()
        """
        Crop a TIFF image to specified bounds
        """
        with rasterio.open(input_path) as src:
            # Check if bounds are within the image
            if not self.check_bounds_within_image(input_path, target_bounds):
                print(f"Proceeding with crop anyway for {input_path}")

            # Get the window for the target bounds
            try:
                window = src.window(*target_bounds)

                # Ensure the window is valid
                if window.width <= 0 or window.height <= 0:
                    raise ValueError(f"Invalid window size: {window}")

                # Read the data within the window
                cropped_data = src.read(window=window)

                # Calculate the transform for the cropped area
                cropped_transform = src.window_transform(window)

                # Update metadata
                cropped_meta = src.meta.copy()
                cropped_meta.update({
                    'height': cropped_data.shape[1],
                    'width': cropped_data.shape[2],
                    'transform': cropped_transform
                })

                # Write the cropped image
                with rasterio.open(output_path, 'w', **cropped_meta) as dst:
                    dst.write(cropped_data)

                print(f"Successfully cropped {input_path} to {output_path}")
                print(f"Output dimensions: {cropped_data.shape[2]} x {cropped_data.shape[1]}")

            except Exception as e:
                print(f"Error cropping {input_path}: {e}")
                raise

        t2 = timeit.default_timer()
        print(f'Time taken to crop tif file{t2 - t1}')

    def crop_single_tiff(self, input_file: str, target_coords: dict, output_file: str = None,
                         buffer_percentage: float = 10.0) -> None:
        """
        Crop a single TIFF file to the specified coordinates with buffer
        """
        if output_file is None:
            # base_name = os.path.splitext(os.path.basename(input_file))[0]
            output_file = f"../../cropped_data_new/_temp.tif"

        if os.path.exists(output_file):
            os.remove(output_file)
            print(f"Removed {output_file}")

            # Define the target coordinates

        print("=== Single File Crop ===")
        print(f"Input: {input_file}")
        print(f"Output: {output_file}")
        print(f"Buffer: {buffer_percentage}%")

        # Calculate crop bounds with buffer
        crop_bounds = self.get_buffer_coordinates(coords=target_coords, buffer_percentage=buffer_percentage)

        # Check if an input file exists
        if not os.path.exists(input_file):
            raise FileNotFoundError(f"Input file not found: {input_file}")

        # Get and display image info
        info = self.get_image_info(input_file)
        print(f"\nInput image info:")
        print(f"  Bounds: {info['bounds']}")
        print(f"  Dimensions: {info['width']} x {info['height']}")
        print(f"  CRS: {info['crs']}")

        # Crop the image
        self.crop_tiff_to_bounds(input_file, output_file, crop_bounds)

        print(f"\n✓ Successfully cropped to: {output_file}")
