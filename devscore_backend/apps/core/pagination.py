"""Standard pagination and list metadata."""

from math import ceil

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "limit"
    max_page_size = 100

    def get_paginated_response(self, data):
        limit = self.get_page_size(self.request) or self.page_size
        total = self.page.paginator.count
        total_pages = ceil(total / limit) if limit else 0
        return Response(
            {
                "success": True,
                "message": "Operation successful",
                "data": {
                    "items": data,
                    "meta": {
                        "page": self.page.number,
                        "limit": limit,
                        "total": total,
                        "totalPages": total_pages,
                    },
                },
            }
        )
