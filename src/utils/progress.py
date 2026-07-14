from tqdm import tqdm


class ProgressTracker:

    def __init__(self, total: int, desc: str = "Processing", unit: str = "items"):
        self.pbar = tqdm(total=total, desc=desc, unit=unit, ncols=80)

    def update(self, n: int = 1):
        self.pbar.update(n)

    def set_description(self, desc: str):
        self.pbar.set_description(desc)

    def set_postfix(self, **kwargs):
        self.pbar.set_postfix(**kwargs)

    def close(self):
        self.pbar.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


class NullProgressTracker:

    def update(self, n: int = 1):
        pass

    def set_description(self, desc: str):
        pass

    def set_postfix(self, **kwargs):
        pass

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass


def create_progress(total: int, desc: str = "Processing", verbose: bool = True) -> ProgressTracker:
    if verbose:
        return ProgressTracker(total, desc)
    return NullProgressTracker()
