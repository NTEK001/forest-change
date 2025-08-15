import os
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from image_information import ImageInformation
from rasterio.transform import Affine
from osgeo import gdal


# build Warp options
def gdal_crop(src_path, dst_path, bounds, dst_srs):
    coords = get_mask_buffer_coordinates(10, bounds)

    warp_opts = gdal.WarpOptions(
        format="GTiff",
        dstSRS=dst_srs,
        outputBounds=coords,
        xRes=30,
        yRes=30,
        resampleAlg=gdal.GRA_NearestNeighbour,
        srcNodata=0,
        dstNodata=0,
        outputType=gdal.GDT_UInt16,
    )

    # perform reprojection + crop + resample
    gdal.Warp(dst_path, src_path, options=warp_opts)

    # # (optional) verify
    # print(gdal.Info(dst_path))
    # s = [f'src path {src_path}\n', f'bounds to which the file will be cropped to {bounds}\n',
    #      f'coordinates after buffer is applied {buffer_coords}\n',
    #      f'gdal info {gdal.Info(dst_path)}']
    # with open('../../logging.txt', 'a') as file:
    #     file.writelines(s)
    #     file.write('===' * 50)
    # file.close()


def get_mask_buffer_coordinates(buffer_percentage, coords):
    """
    This function takes Upper_Left and Lower_Right Coordinates to get Coordinates which are some percentage from the boundary.

    :param buffer_percentage: Percentage the image will be cropped from the boundary.
    :param coords: Upper left and lower right coordinates
    :return: Tuple[float, float, float, float]
    """

    min_x = coords[0]  # left
    max_x = coords[2]  # right
    min_y = coords[1]  # Lower right has smaller y # bottom
    max_y = coords[3]  # Upper left has larger y # top

    # print(f"Original bounds: ({min_x}, {min_y}, {max_x}, {max_y})")
    # print(f"Original dimensions: {width} x {height}")
    # print(f"Buffer applied: {buffer_x:.2f} units in X, {buffer_y:.2f} units in Y")
    # print(f"Buffered bounds: ({buffered_min_x}, {buffered_min_y}, {buffered_max_x}, {buffered_max_y})")
    # print(f"New dimensions: {buffered_max_x - buffered_min_x} x {buffered_max_y - buffered_min_y}")

    return min_x, min_y, max_x, max_y


def reproject_tif_preserve_dimensions(input_file: str, output_file: str,
                                      target_crs: str) -> None:
    """
    Reproject a TIFF file to desired CRS while preserving original height and width

    Args:
        input_file: Path to input TIFF file
        output_file: Path to output reprojected TIFF file
        target_crs: Target coordinate reference system (e.g., "EPSG:32645")
    """
    print(f"=== Reprojecting TIFF ===")
    print(f"Input: {input_file}")
    # print(f"Output: {output_file}")
    # print(f"Target CRS: {target_crs}")

    # Check if input file exists
    if not os.path.exists(input_file):
        raise FileNotFoundError(f"Input file not found: {input_file}")

    with rasterio.open(input_file) as src:
        # print(f"Original CRS: {src.crs}")
        # print(f"Original dimensions: {src.width} x {src.height}")
        # print(f"Original bounds: {src.bounds}")

        # Check if reprojection is needed
        if str(src.crs) == target_crs:
            print(f"Image already in {target_crs}, copying file...")
            # Simply copy the file if CRS matches
            import shutil
            shutil.copy2(input_file, output_file)
            return

        print(f"Reprojecting from {src.crs} to {target_crs}...")

        res = (30, 30)

        # Calculate transform for reprojection while preserving dimensions
        transform, _, _ = calculate_default_transform(
            src.crs, target_crs, src.width, src.height, *src.bounds, resolution=res
        )

        # Use original dimensions
        target_width = src.width
        target_height = src.height

        # Update metadata for reprojected image
        kwargs = src.meta.copy()
        kwargs.update({
            'crs': target_crs,
            'transform': transform,
            'width': target_width,
            'height': target_height
        })

        # Create output directory if it doesn't exist
        output_dir = os.path.dirname(output_file)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        # Create reprojected image
        with rasterio.open(output_file, 'w', **kwargs) as dst:
            for i in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, i),
                    destination=rasterio.band(dst, i),
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs=target_crs,
                    resampling=Resampling.nearest
                )
        inspect_result(output_file)

        # print(f"✓ Reprojected to {target_crs}")
        # print(f"Output dimensions: {target_width} x {target_height}")

        # Verify output
        # with rasterio.open(output_file) as dst:
        #     print(f"Output bounds: {dst.bounds}")
        #     print(f"Output CRS: {dst.crs}")


def get_image_info(tiff_path: str) -> dict:
    """
    Get comprehensive information about a TIFF image
    """
    if not os.path.exists(tiff_path):
        raise FileNotFoundError(f"File not found: {tiff_path}")

    with rasterio.open(tiff_path) as src:
        return {
            'bounds': src.bounds,
            'crs': src.crs,
            'transform': src.transform,
            'width': src.width,
            'height': src.height,
            'count': src.count,
            'dtype': src.dtypes[0],
            'nodata': src.nodata,
            'pixel_size_x': src.transform[0],
            'pixel_size_y': abs(src.transform[4])
        }


def inspect_result(output_file: str) -> None:
    """
    Inspect the final result
    """
    if os.path.exists(output_file):
        print(f"\n=== Inspecting Result: {output_file} ===")
        info = get_image_info(output_file)

        for key, value in info.items():
            print(f"{key}: {value}")

        # Calculate pixel size
        bounds = info['bounds']
        width = info['width']
        height = info['height']

        pixel_size_x = (bounds.right - bounds.left) / width
        pixel_size_y = (bounds.top - bounds.bottom) / height

        print(f"Pixel size: {pixel_size_x:.6f} x {pixel_size_y:.6f}")
        print(f"Coverage area: {bounds.right - bounds.left:.2f} x {bounds.top - bounds.bottom:.2f} units")

