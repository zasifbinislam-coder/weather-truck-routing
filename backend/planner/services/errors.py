class PlanError(Exception):
    """A problem the user can be told about."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status
