from pydantic import BaseModel


class MemberDashboardResponse(BaseModel):

    total_borrowed_books: int = 0

    currently_borrowed_books: int = 0

    total_returned_books: int = 0

    total_overdue_books: int = 0

    total_borrowing_transactions: int = 0

    max_borrowed_books: int = 0

    remaining_borrowing_limit: int = 0

    borrowed_percentage: float = 0.0

    returned_percentage: float = 0.0
