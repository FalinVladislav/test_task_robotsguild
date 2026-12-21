class AnalysisError(Exception):
    def __init__(self, status: int, code: str, message: str, retry_after: int | None = None):
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after
        super().__init__(code)


def invalid_result() -> AnalysisError:
    return AnalysisError(502, "invalid_result", "Не удалось получить полные итоги. Попробуйте ещё раз.")


def unavailable() -> AnalysisError:
    return AnalysisError(503, "unavailable", "Сервис временно недоступен. Попробуйте позже.")
