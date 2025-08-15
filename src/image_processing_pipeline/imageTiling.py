import os
import numpy as np
import rasterio
from rasterio.windows import Window
import timeit
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Tuple, List
import threading
from image_information import ImageInformation
import math


def split_tiff_into_patches(
        input_path: str,
        output_dir: str,
        patch_size: int,
        step_size: int = None,
        pad_value: int = 0,
        save_format: str = "tif",
        compression: str = "LZW",
        predictor: int = 2,
        max_workers: int = 5,
) -> int:
    """
    Split a TIFF file into smaller patches with optional overlap and padding
    using multithreading for improved performance.

    Args:
        input_path: Path to input TIFF file
        output_dir: Directory to save output patches
        patch_size: Size of square patches (in pixels)
        step_size: Step size between patches (default = patch_size)
        pad_value: Padding value for areas outside image bounds
        save_format: Output file format ('tif', 'png', etc.)
        compression: Compression algorithm ('LZW', 'DEFLATE', 'ZSTD', None)
        predictor: Predictor for compression (1=None, 2=Horizontal, 3=Float)
        max_workers: Maximum number of threads to use

    Returns:
        Number of patches created
    """
    t1 = timeit.default_timer()

    # Clean output directory
    _clean_output_directory(output_dir)
    os.makedirs(output_dir, exist_ok=True)

    # Set default step size
    if step_size is None:
        step_size = patch_size

    # Get image info and calculate patch positions
    with rasterio.open(input_path) as src:
        height, width = src.height, src.width
        base_meta = src.meta.copy()

        # Calculate starting positions
        h_starts, w_starts = _calculate_patch_positions(
            height, width, patch_size, step_size
        )

        # Create list of patch jobs
        patch_jobs = []
        patch_count = 0
        for h in h_starts:
            for w in w_starts:
                patch_jobs.append((patch_count, h, w))
                patch_count += 1

    # Process patches in parallel
    successful_patches = _process_patches_parallel(
        input_path,
        patch_jobs,
        output_dir,
        patch_size,
        pad_value,
        save_format,
        compression,
        predictor,
        base_meta,
        max_workers,
    )

    t2 = timeit.default_timer()
    print(f"Time taken to tile images: {t2 - t1:.2f}s")
    return successful_patches


def _clean_output_directory(output_dir: str) -> None:
    """Clean existing files in output directory."""
    if os.path.exists(output_dir):
        for filename in os.listdir(output_dir):
            file_path = os.path.join(output_dir, filename)
            if os.path.isfile(file_path):
                os.remove(file_path)


def _calculate_patch_positions(
        height: int, width: int, patch_size: int, step_size: int
) -> Tuple[List[int], List[int]]:
    """Calculate starting positions for patches."""
    h_starts = []
    w_starts = []

    # Handle height dimension
    if height < patch_size:
        h_starts = [0]
    else:
        h_starts = list(range(0, height - patch_size + 1, step_size))
        if (height - patch_size) % step_size != 0:
            h_starts.append(height - patch_size)

    # Handle width dimension
    if width < patch_size:
        w_starts = [0]
    else:
        w_starts = list(range(0, width - patch_size + 1, step_size))
        if (width - patch_size) % step_size != 0:
            w_starts.append(width - patch_size)

    return h_starts, w_starts


def _process_single_patch(
        input_path: str,
        patch_id: int,
        h: int,
        w: int,
        output_dir: str,
        patch_size: int,
        pad_value: int,
        save_format: str,
        compression: str,
        predictor: int,
        base_meta: dict,
) -> bool:
    """Process a single patch - this function will run in separate threads."""
    try:
        # Each thread opens its own connection to the file
        with rasterio.open(input_path) as src:
            # Create window for current patch
            window = Window(w, h, patch_size, patch_size)

            # Read with padding if needed
            patch = src.read(window=window, boundless=True, fill_value=pad_value)

            # Calculate new transform for this patch
            transform = rasterio.windows.transform(window, src.transform)

            # Prepare output metadata
            meta = base_meta.copy()
            meta.update(
                {
                    "height": patch_size,
                    "width": patch_size,
                    "transform": transform,
                    "compress": compression,
                    "predictor": predictor,
                }
            )

            # Write patch to file
            output_path = os.path.join(output_dir, f"patch_{patch_id}.{save_format}")
            with rasterio.open(output_path, "w", **meta) as dst:
                dst.write(patch)

        return True

    except Exception as e:
        print(f"Error processing patch {patch_id}: {e}")
        return False


def _process_patches_parallel(
        input_path: str,
        patch_jobs: List[Tuple[int, int, int]],
        output_dir: str,
        patch_size: int,
        pad_value: int,
        save_format: str,
        compression: str,
        predictor: int,
        base_meta: dict,
        max_workers: int,
) -> int:
    """Process patches in parallel using ThreadPoolExecutor."""
    successful_patches = 0

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all jobs
        future_to_patch = {
            executor.submit(
                _process_single_patch,
                input_path,
                patch_id,
                h,
                w,
                output_dir,
                patch_size,
                pad_value,
                save_format,
                compression,
                predictor,
                base_meta,
            ): patch_id
            for patch_id, h, w in patch_jobs
        }

        # Process completed futures
        for future in as_completed(future_to_patch):
            patch_id = future_to_patch[future]
            try:
                success = future.result()
                if success:
                    successful_patches += 1
                    if successful_patches % 100 == 0:
                        print(f"Processed {successful_patches} patches")
            except Exception as e:
                print(f"Patch {patch_id} generated an exception: {e}")

    return successful_patches


# Alternative version using batch processing for even better performance
def split_tiff_into_patches_batch(
        input_path: str,
        output_dir: str,
        patch_size: int,
        step_size: int = None,
        pad_value: int = 0,
        save_format: str = "tif",
        compression: str = "LZW",
        predictor: int = 2,
        max_workers: int = 4,
        batch_size: int = 50,
) -> int:
    """
    Batch processing version that processes multiple patches per thread.
    More efficient for large numbers of small patches.
    """
    t1 = timeit.default_timer()

    _clean_output_directory(output_dir)
    os.makedirs(output_dir, exist_ok=True)

    if step_size is None:
        step_size = patch_size

    with rasterio.open(input_path) as src:
        height, width = src.height, src.width
        base_meta = src.meta.copy()
        h_starts, w_starts = _calculate_patch_positions(
            height, width, patch_size, step_size
        )

        # Create batches of patch jobs
        patch_jobs = []
        patch_count = 0
        for h in h_starts:
            for w in w_starts:
                patch_jobs.append((patch_count, h, w))
                patch_count += 1

        # Split into batches
        batches = [
            patch_jobs[i: i + batch_size]
            for i in range(0, len(patch_jobs), batch_size)
        ]

    # Process batches in parallel
    successful_patches = 0
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_batch = {
            executor.submit(
                _process_patch_batch,
                input_path,
                batch,
                output_dir,
                patch_size,
                pad_value,
                save_format,
                compression,
                predictor,
                base_meta,
            ): i
            for i, batch in enumerate(batches)
        }

        for future in as_completed(future_to_batch):
            batch_id = future_to_batch[future]
            try:
                batch_success_count = future.result()
                successful_patches += batch_success_count
                print(f"Completed batch {batch_id + 1}/{len(batches)}")
            except Exception as e:
                print(f"Batch {batch_id} generated an exception: {e}")

    t2 = timeit.default_timer()
    print(f"Time taken to tile images: {t2 - t1:.2f}s")
    return successful_patches


def _process_patch_batch(
        input_path: str,
        batch_jobs: List[Tuple[int, int, int]],
        output_dir: str,
        patch_size: int,
        pad_value: int,
        save_format: str,
        compression: str,
        predictor: int,
        base_meta: dict,
) -> int:
    """Process a batch of patches in a single thread."""
    successful_count = 0
    with rasterio.open(input_path) as src:
        for patch_id, h, w in batch_jobs:
            try:
                window = Window(w, h, patch_size, patch_size)
                patch = src.read(
                    window=window, boundless=True, fill_value=pad_value
                )
                transform = rasterio.windows.transform(window, src.transform)

                meta = base_meta.copy()
                meta.update(
                    {
                        "height": patch_size,
                        "width": patch_size,
                        "transform": transform,
                        "compress": compression,
                        "predictor": predictor,
                    }
                )

                output_path = os.path.join(
                    output_dir, f"patch_{patch_id}.{save_format}"
                )
                with rasterio.open(output_path, "w", **meta) as dst:
                    dst.write(patch)

                successful_count += 1

            except Exception as e:
                print(f"Error processing patch {patch_id}: {e}")

    return successful_count


# ====================================================================================
#                           mask-tiling
# ====================================================================================
def split_into_patches(
        input_path: str,
        output_dir: str,
        patch_size: int,
        isMask: bool,
        isTestData: bool,
        step_size: int = None,
        pad_value: int = 0,
        save_format: str = 'tif',
        compression: str = 'LZW',
        predictor: int = 2,
) -> int:
    """
    Split a TIFF file into smaller patches with optional overlap and padding

    Args:
        input_path: Path to input TIFF file
        output_dir: Directory to save output patches
        patch_size: Size of square patches (in pixels)
        step_size: Step size between patches (default = patch_size)
        pad_value: Padding value for areas outside image bounds
        save_format: Output file format ('tif', 'png', etc.)
        compression: Compression algorithm ('LZW', 'DEFLATE', 'ZSTD', None)
        predictor: Predictor for compression (1=None, 2=Horizontal, 3=Float)

    Returns:
        Number of patches created
    """
    t1 = timeit.default_timer()
    if not isMask:
        _clean_output_directory(output_dir)

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Set default step size = patch size (no overlap)
    if step_size is None:
        step_size = patch_size

    with rasterio.open(input_path) as src:
        # Get image dimensions
        height, width = src.height, src.width
        num_bands = src.count

        # Calculate starting positions
        h_starts = []
        w_starts = []

        # Handle height dimension
        if height < patch_size:
            h_starts = [0]
        else:
            h_starts = list(range(0, height - patch_size + 1, step_size))
            if (height - patch_size) % step_size != 0:
                h_starts.append(height - patch_size)

        # Handle width dimension
        if width < patch_size:
            w_starts = [0]
        else:
            w_starts = list(range(0, width - patch_size + 1, step_size))
            if (width - patch_size) % step_size != 0:
                w_starts.append(width - patch_size)

        if isMask:
            if not isTestData:
                counts = ImageInformation.read_file('../../cropped_data_new/count.txt')
                mask_count = counts[2]
            else:
                counts = ImageInformation.read_file('./test_data/count.txt')
                mask_count = counts[2]
        # Process all patches
        patch_count = 0
        for h in h_starts:
            for w in w_starts:
                # Create window for current patch
                window = Window(w, h, patch_size, patch_size)

                # Read with padding if needed
                patch = src.read(
                    window=window,
                    boundless=True,
                    fill_value=pad_value
                )

                # Calculate new transform for this patch
                transform = rasterio.windows.transform(window, src.transform)

                # Prepare output metadata with compression
                meta = src.meta.copy()
                meta.update({
                    'height': patch_size,
                    'width': patch_size,
                    'transform': transform,
                    'compress': compression,
                    'predictor': predictor
                })

                # Write patch to file
                if isMask:
                    output_path = os.path.join(
                        output_dir,
                        f'patch_{mask_count}.{save_format}'
                    )
                    mask_count += 1
                else:
                    output_path = os.path.join(
                        output_dir,
                        f'patch_{patch_count}.{save_format}'
                    )
                with rasterio.open(output_path, 'w', **meta) as dst:
                    dst.write(patch)
                patch_count += 1
        if isMask:
            if not isTestData:
                ImageInformation.update_specific_count('../../cropped_data_new/count.txt', 'MASK_COUNT',
                                                           patch_count)
            else:
                ImageInformation.update_specific_count('./test_data/count.txt', 'MASK_COUNT',
                                                           patch_count)
    t2 = timeit.default_timer()
    print(f'Time taken to tile images: {t2 - t1}')
    return patch_count
