"""Names accessed dynamically by unittest.mock; never executed as application code.

Mock reads these attributes internally. Every entry is explained in reports/analysis.md.
"""

from unittest.mock import Mock

Mock.return_value
Mock.side_effect
