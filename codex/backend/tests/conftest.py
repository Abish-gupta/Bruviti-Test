"""Point all data at a throwaway temp dir before any app module imports."""

import os
import tempfile

os.environ.setdefault("DIS_DATA_DIR", tempfile.mkdtemp(prefix="dis-test-"))
