from app.models import LibraryConfig


def get_library_config():
    """
    Returns the full JSON config from DB.
    """
    return LibraryConfig.get_rules()


def get_loan_rules():
    """
    Shortcut for loan-related rules.
    """
    return get_library_config().get("loan_rules", {})
