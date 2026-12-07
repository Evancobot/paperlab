"""统计过程包：导入即注册（@procedure 装饰器在导入时写入 registry）。"""

from . import descriptives  # noqa: F401
from . import frequencies  # noqa: F401
from . import crosstab  # noqa: F401
from . import ttest  # noqa: F401
from . import anova  # noqa: F401
from . import correlation  # noqa: F401
from . import regression  # noqa: F401
from . import normality  # noqa: F401
