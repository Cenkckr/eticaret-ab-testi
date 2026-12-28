"""Central configuration paths, open dataset URLs, and statistical defaults."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data"
DATA_RAW_DIR = DATA_DIR / "raw"
DATA_PROCESSED_DIR = DATA_DIR / "processed"
BI_EXPORTS_DIR = DATA_PROCESSED_DIR / "bi_exports"

SQL_DIR = PROJECT_ROOT / "sql"
SQLITE_SQL_DIR = SQL_DIR / "sqlite"
SQLITE_DB_PATH = DATA_PROCESSED_DIR / "analytics.db"

DASHBOARDS_DIR = PROJECT_ROOT / "dashboards"
DASHBOARDS_ASSETS_DIR = DASHBOARDS_DIR / "assets"
INTERACTIVE_DASHBOARD_PATH = DASHBOARDS_DIR / "interactive_dashboard.html"

REPORTS_DIR = PROJECT_ROOT / "reports"
ANALYSIS_RESULTS_PATH = REPORTS_DIR / "analysis_results.json"

# Public open datasets (verified HTTP 200)
ONLINE_RETAIL_URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx"
)
COOKIE_CATS_URL = (
    "https://raw.githubusercontent.com/zunaira-ahmad/cookie-cats-ab-test/main/cookie_cats.csv"
)
ECOM_AB_URL = (
    "https://raw.githubusercontent.com/beery4010/Analyze-AB-Test-Results/master/ab_data.csv"
)

ONLINE_RETAIL_RAW = DATA_RAW_DIR / "Online_Retail.xlsx"
ONLINE_RETAIL_ORDERS_CACHE = DATA_PROCESSED_DIR / "online_retail_orders.csv"
COOKIE_CATS_RAW = DATA_RAW_DIR / "cookie_cats.csv"
ECOM_AB_RAW = DATA_RAW_DIR / "ab_data.csv"
ECOM_AB_CLEAN_CACHE = DATA_PROCESSED_DIR / "ecom_ab_clean.csv"

# Non-product stock codes in UCI Online Retail
NON_PRODUCT_CODES = frozenset(
    {"POST", "D", "DOT", "M", "BANK CHARGES", "AMAZONFEE", "S", "CRUK", "C2", "B"}
)

# Statistical defaults
DEFAULT_ALPHA = 0.05
DEFAULT_POWER = 0.80
SRM_ALPHA = 0.001
RANDOM_SEED = 42
BOOTSTRAP_ITERATIONS = 5000
BAYESIAN_DRAWS = 50000
DEFAULT_ROPE = 0.001


def ensure_directories() -> None:
    """Create required output directories if they do not exist."""
    for directory in (
        DATA_RAW_DIR,
        DATA_PROCESSED_DIR,
        BI_EXPORTS_DIR,
        DASHBOARDS_ASSETS_DIR,
        REPORTS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
