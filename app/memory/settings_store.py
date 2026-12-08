
from app.memory.database import Database
from app.memory.models import AppSetting


class SettingsStore:

    def __init__(self, database: Database):
        self.database = database

    def set(self, key: str, value) -> None:

        if not key or not key.strip():
            raise ValueError("Setting key cannot be empty.")

        with self.database.session() as session:

            setting = session.get(AppSetting, key)

            if setting is None:
                setting = AppSetting(
                    key=key,
                    value=value
                )

                session.add(setting)

            else:
                setting.value = value

    def get(self, key: str, default=None):

        with self.database.session() as session:

            setting = session.get(AppSetting, key)

            if setting is None:
                return default

            return setting.value

    def delete(self, key: str) -> bool:

        with self.database.session() as session:

            setting = session.get(AppSetting, key)

            if setting is None:
                return False

            session.delete(setting)

            return True

    def get_all(self) -> dict:

        with self.database.session() as session:

            settings = session.query(AppSetting).all()

            return {
                setting.key: setting.value
                for setting in settings
            }
