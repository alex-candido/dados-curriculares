import sys

from django.conf import settings

sys.path.insert(0, str(settings.REPO_DIR / "extractor" / "adapters"))

import sigaa  # noqa: E402
