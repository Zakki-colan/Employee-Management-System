import asyncio
import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import ( get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html,)
from fastapi.responses import HTMLResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.databased import SessionLocal, engine
from contextlib import asynccontextmanager
from app import models  # noqa: F401
from app.routers import (
    attendance,
    auth,
    dashboard,
    departments,
    employee_document,
    employee_promotion,
    employees,
    holidays,
    leaves,
    notifications,
    projects,
    tasks,
    assets,
    expenses,
)
from app.utils.response import error_response
from app.services import attendance_service
from starlette.concurrency import run_in_threadpool

logger = logging.getLogger(__name__)


def _run_automatic_attendance_checkout() -> int:
    db = SessionLocal()
    try:
        return attendance_service.auto_checkout_attendances(db)
    finally:
        db.close()


async def _automatic_attendance_checkout_loop() -> None:
    while True:
        try:
            checked_out = await run_in_threadpool(
                _run_automatic_attendance_checkout
            )
            if checked_out:
                logger.info(
                    "Automatically checked out %s attendance sessions", checked_out
                )
        except Exception:
            logger.exception("Automatic attendance checkout failed")

        await asyncio.sleep(60)

@asynccontextmanager
async def lifespan(app: FastAPI):
    
    print("Starting EMS Application...")

    try:
        with engine.connect() as connection:
            print("Database connection successful!")

    except Exception as e:
        print(f"Database connection failed: {e}")
        raise

    checkout_task = asyncio.create_task(_automatic_attendance_checkout_loop())
    try:
        yield
    finally:
        checkout_task.cancel()
        try:
            await checkout_task
        except asyncio.CancelledError:
            pass

    print("Shutting down EMS Application...")

    engine.dispose()

    print("Database connections closed!")

app = FastAPI(
    title="Employee Management System(EMS)",
    description=(
        "A smart API for workforce management, employee records, "
        "leave tracking, attendance, and promotions."
    ),
    version="1.0.0",
    docs_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/docs", include_in_schema=False)
async def swagger_docs(request: Request):
    root_path = request.scope.get("root_path", "").rstrip("/")
    docs = get_swagger_ui_html(
        openapi_url=f"{root_path}{app.openapi_url}",
        title=f"{app.title} - Swagger UI",
        oauth2_redirect_url=f"{root_path}/docs/oauth2-redirect",
    )
    styles = """
    <style>
      #operations-Leaves-get_leave_history_leaves_history_get :is(
        .parameters thead,
        tr[data-param-name="status"][data-param-in="query"] .parameters-col_name,
        tr[data-param-name="status"][data-param-in="query"] .parameter__enum,
        tr[data-param-name="status"][data-param-in="query"] .parameter__default,
        tr[data-param-name="status"][data-param-in="query"] select option[value=""]
      ) {
        display: none;
      }
      .leave-session-dropdown {
        align-items: center;
        display: flex;
        gap: 0.75rem;
        margin: 0.75rem 0;
      }
      .leave-session-dropdown select {
        min-width: 12rem;
        padding: 0.4rem;
      }
      .leave-session-dropdown__status {
        color: #b42318;
      }
    </style>
    """
    scripts = """
    <script>
      (() => {
        const operationId = "operations-Leaves-apply_for_leave_leaves__post";
        const allowedValues = new Set(["0", "1", "2"]);
        let enhancementScheduled = false;

        function setStatus(status, message) {
          if (status.textContent !== message) {
            status.textContent = message;
          }
        }

        function enhanceLeaveRequest() {
          const operation = document.getElementById(operationId);
          const textarea = operation?.querySelector("textarea.body-param__text");
          if (!operation || !textarea) return;

          let control = operation.querySelector(".leave-session-dropdown");
          if (!control) {
            control = document.createElement("div");
            control.className = "leave-session-dropdown";
            control.innerHTML = `
              <label for="leave-session-selection">Leave duration</label>
              <select id="leave-session-selection">
                <option value="0">Full day</option>
                <option value="1">Half day - Session 1</option>
                <option value="2">Half day - Session 2</option>
              </select>
              <span class="leave-session-dropdown__status" role="status"></span>
            `;
            textarea.parentElement.parentElement.insertBefore(
              control,
              textarea.parentElement
            );
          }

          const selection = control.querySelector("select");
          const status = control.querySelector(
            ".leave-session-dropdown__status"
          );
          control._leaveRequestTextarea = textarea;

          function syncFromRequestBody() {
            try {
              const payload = JSON.parse(control._leaveRequestTextarea.value);
              const value =
                payload.half_day_session == null
                  ? "0"
                  : String(payload.half_day_session);
              if (!allowedValues.has(value)) {
                setStatus(status, "Choose 0, 1, or 2 for leave duration.");
                return;
              }
              selection.value = value;
              setStatus(status, "");
            } catch {
              setStatus(status, "Enter valid JSON before changing duration.");
            }
          }

          function updateRequestBody() {
            try {
              const editor = control._leaveRequestTextarea;
              const payload = JSON.parse(editor.value);
              payload.half_day_session = Number(selection.value);
              const valueSetter = Object.getOwnPropertyDescriptor(
                HTMLTextAreaElement.prototype,
                "value"
              ).set;
              valueSetter.call(editor, JSON.stringify(payload, null, 2));
              editor.dispatchEvent(new Event("input", { bubbles: true }));
              setStatus(status, "");
            } catch {
              setStatus(status, "Enter valid JSON before changing duration.");
            }
          }

          if (control._leaveRequestTextareaBound !== textarea) {
            textarea.addEventListener("input", syncFromRequestBody);
            control._leaveRequestTextareaBound = textarea;
          }
          if (!control._leaveSessionChangeBound) {
            selection.addEventListener("change", updateRequestBody);
            control._leaveSessionChangeBound = true;
          }
          syncFromRequestBody();
        }

        function scheduleEnhancement() {
          if (enhancementScheduled) return;
          enhancementScheduled = true;
          window.requestAnimationFrame(() => {
            enhancementScheduled = false;
            enhanceLeaveRequest();
          });
        }

        function containsLeaveOperation(node) {
          return (
            node instanceof Element &&
            (node.id === operationId ||
              node.querySelector(`#${operationId}`) !== null)
          );
        }

        new MutationObserver((mutations) => {
          const operation = document.getElementById(operationId);
          const control = operation?.querySelector(".leave-session-dropdown");
          const relevantChange = mutations.some((mutation) => {
            if (control && control.contains(mutation.target)) return false;
            if (operation && operation.contains(mutation.target)) return true;
            return [...mutation.addedNodes, ...mutation.removedNodes].some(
              containsLeaveOperation
            );
          });

          if (relevantChange) scheduleEnhancement();
        }).observe(
          document.documentElement,
          { childList: true, subtree: true }
        );
        enhanceLeaveRequest();
      })();
    </script>
    """
    return HTMLResponse(
        bytes(docs.body)
        .decode()
        .replace("</head>", f"{styles}</head>", 1)\
        .replace("</body>", f"{scripts}</body>", 1)
    )


@app.get("/docs/oauth2-redirect", include_in_schema=False)
async def swagger_oauth2_redirect():
    return get_swagger_ui_oauth2_redirect_html()


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
):
    message = (
        exc.detail
        if isinstance(exc.detail, str)
        else "The request could not be completed."
    )

    return error_response(
        message=message,
        status_code=exc.status_code,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    errors = [
        {
            "field": ".".join(str(part) for part in error["loc"]),
            "message": error["msg"],
        }
        for error in exc.errors()
    ]

    return error_response(
        message="Please check the submitted information.",
        status_code=400,
        data={"errors": errors},
    )


@app.exception_handler(Exception)
async def general_exception_handler(
    request: Request,
    exc: Exception,
):
    logger.error(
        "Unhandled API error",
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    return error_response(
        message="An unexpected error occurred. Please try again later.",
        status_code=500,
    )


app.include_router(auth.router, prefix="/auth", tags=["Authentication"])

app.include_router(employees.router, prefix="/employees", tags=["Employees"])

app.include_router(departments.router, prefix="/departments", tags=["Department"])

app.include_router(attendance.router, prefix="/attendance", tags=["Attendance"])

app.include_router( employee_promotion.router, prefix="/employees", tags=["Promotions"],)

app.include_router(assets.router, prefix="/assets", tags=["Assets"],)

app.include_router( projects.router, prefix="/projects", tags=["Projects"],)

app.include_router(tasks.router, prefix="/tasks", tags=["Tasks"],)

app.include_router(leaves.router, prefix="/leaves", tags=["Leaves"])

app.include_router(employee_document.router, prefix="/document", tags=["Documents"])

app.include_router(
    expenses.router,
    prefix="/expenses",
    tags=["Expenses"]
)

app.include_router(notifications.router, prefix="/notifications", tags=["Notification"])

app.include_router(holidays.router, prefix="/holidays", tags=["Holiday"])

app.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])
