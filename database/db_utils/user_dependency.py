from typing import Annotated

from fastapi import Depends, Security

from routers.auth.auth_utils import get_current_user

user_dependency = Annotated[dict, Depends(get_current_user)]

todo_read_dependency = Annotated[
    dict,
    Security(
        get_current_user,
        scopes=["todos:read"]
    )
]

todo_write_dependency = Annotated[
    dict,
    Security(
        get_current_user,
        scopes=["todos:write"]
    )
]