"""What the app is told when something goes wrong. Details go to the server's log. The
app only gets something it can show."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from ..agents.llm import ModelError
from ..services import errors

log = logging.getLogger("uvicorn.error")

STATUS = {
    errors.SignInNeeded: 401,
    errors.SignInFailed: 401,
    errors.ConsentNeeded: 403,
    errors.NotAllowed: 404,
    errors.StillAnswering: 409,
    errors.TooManyMessages: 429,
    errors.Unavailable: 503,
}


async def refused(_: Request, error: errors.Refused) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, STATUS[type(error)])


async def model_failed(_: Request, error: ModelError) -> JSONResponse:
    log.error("Model failed: %s", error)
    return JSONResponse(
        {"detail": "The coach can't answer right now. Please try again."}, 502
    )


async def database_failed(_: Request, error: PyMongoError) -> JSONResponse:
    log.error("Database failed: %s", error)
    return JSONResponse(
        {"detail": "Your data can't be reached right now. Please try again."}, 503
    )


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(errors.Refused, refused)
    app.add_exception_handler(ModelError, model_failed)
    app.add_exception_handler(PyMongoError, database_failed)
