"""Stratified train/val/test split."""

import random

from .config import PipelineConfig
from .window import Window


class DatasetSplitter:
    """Split windows into train/val/test with stratified sampling."""

    def split(self, windows: list[Window], config: PipelineConfig) -> tuple[list[Window], list[Window], list[Window]]:
        """Split windows into train, val, test maintaining gesture ratios.

        Args:
            windows: All windows to split.
            config: Pipeline config with split ratios.

        Returns:
            (train, val, test) lists of Window.
        """
        if not windows:
            return [], [], []

        # Group by label
        by_label: dict[str, list[Window]] = {}
        for w in windows:
            by_label.setdefault(w.label, []).append(w)

        train: list[Window] = []
        val: list[Window] = []
        test: list[Window] = []

        train_r = config.train_ratio
        val_r = config.val_ratio

        for label, group in by_label.items():
            random.shuffle(group)
            n = len(group)
            n_train = max(1, int(n * train_r))
            n_val = max(0, int(n * val_r))
            # Ensure at least 1 test sample if n >= 3
            if n >= 3 and n_train + n_val >= n:
                n_val = n - n_train - 1

            train.extend(group[:n_train])
            val.extend(group[n_train:n_train + n_val])
            test.extend(group[n_train + n_val:])

        random.shuffle(train)
        random.shuffle(val)
        random.shuffle(test)

        return train, val, test
