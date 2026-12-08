
from app.core.events import EventBus
from app.utils.logger import logger


class ApplicationLifecycle:

    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    FAILED = "failed"

    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus
        self.state = self.STOPPED

    def startup(self):

        if self.state != self.STOPPED:
            raise RuntimeError(
                f"Cannot start FRIDAY from state: {self.state}"
            )

        self.state = self.STARTING

        try:
            logger.info("FRIDAY application is starting...")

            self.event_bus.publish("application.starting")

            logger.info("Initializing core services...")

        except Exception:
            self.state = self.FAILED
            logger.exception("FRIDAY lifecycle startup failed.")
            raise

    def mark_ready(self):

        if self.state != self.STARTING:
            raise RuntimeError(
                "FRIDAY must be starting before becoming ready."
            )

        try:
            self.event_bus.publish("application.started")

            self.state = self.RUNNING

            logger.info("FRIDAY is ready.")

        except Exception:
            self.state = self.FAILED
            logger.exception("FRIDAY failed to become ready.")
            raise

    def shutdown(self):

        if self.state == self.STOPPED:
            return

        self.state = self.STOPPING

        try:
            logger.info("FRIDAY application is shutting down...")

            self.event_bus.publish("application.stopping")

        finally:
            self.state = self.STOPPED

            logger.info("FRIDAY shutdown completed.")
