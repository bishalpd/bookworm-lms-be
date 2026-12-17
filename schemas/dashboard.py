from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AdminDashboardSummary(BaseModel):
    total_users: int = 0
    total_members: int = 0
    total_admins: int = 0
    total_books: int = 0
    total_book_copies: int = 0
    available_book_copies: int = 0
    total_branches: int = 0
    total_overdue_borrowers: int = 0


class AdminBorrowingStatistics(BaseModel):
    total_borrowed_books: int = 0
    currently_borrowed_books: int = 0
    total_returned_books: int = 0
    total_overdue_books: int = 0
    total_borrowing_transactions: int = 0
    borrowed_percentage: float = 0.0
    returned_percentage: float = 0.0


class DashboardOverdueBorrower(BaseModel):
    borrowing_id: int
    borrowing_number: str
    member_id: int
    member_name: str
    branch_id: int
    branch_name: str
    due_at: datetime
    overdue_books: int
    overdue_days: int


class DashboardAdminResponse(BaseModel):
    id: int
    name: str
    username: str
    email: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class DashboardBranchResponse(BaseModel):
    id: int
    name: str
    location: str
    contact_no: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class AdminDashboardResponse(BaseModel):
    summary: AdminDashboardSummary
    borrowing_statistics: AdminBorrowingStatistics
    overdue_borrowers: list[DashboardOverdueBorrower]
    admins: list[DashboardAdminResponse]
    branches: list[DashboardBranchResponse]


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
