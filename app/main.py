
import sys

from PySide6.QtWidgets import QApplication

from app.bootstrap import FridayApplication
from app.core.error_handle import handle_exception
from app.ui.main_window import FridayMainWindow


def main():

    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName("FRIDAY")

    application = FridayApplication()

    try:
        status = application.start()

        print(
            f"FRIDAY started successfully: "
            f"{status['health']['status']}"
        )

        window = FridayMainWindow(
            health_monitor=application.health_monitor,
            services=application.services
        )

        window.show()

        return qt_app.exec()

    except Exception as error:

        safe_message = handle_exception(
            error,
            "FRIDAY application startup"
        )

        print(safe_message)

        return 1

    finally:
        application.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
