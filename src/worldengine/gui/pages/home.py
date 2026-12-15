"""WCE desktop overview page."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from worldengine.application import ApplicationContext


class HomePage(QWidget):
    """Initial desktop overview."""

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()

        self.context = context

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)

        welcome = QLabel("Welcome to World Construction Engine")
        welcome.setObjectName("welcomeTitle")
        welcome.setWordWrap(True)

        description = QLabel(
            "A structured environment for designing, validating, "
            "and constructing interconnected digital worlds."
        )
        description.setWordWrap(True)

        layout.addWidget(welcome)
        layout.addWidget(description)

        workspace_card = self._create_card(
            "Workspace",
            str(context.storage_layout.workspace_root),
        )

        configuration_card = self._create_card(
            "Configuration",
            (
                str(context.settings.config_path)
                if context.settings.config_path is not None
                else "Using built-in defaults"
            ),
        )

        architecture_card = self._create_card(
            "Application architecture",
            "Shared application services · Local-first · Offline-capable",
        )

        layout.addWidget(workspace_card)
        layout.addWidget(configuration_card)
        layout.addWidget(architecture_card)

        next_steps = QLabel(
            "Use the navigation to manage projects, validate blueprints, "
            "organize assets, inspect construction plans, and transfer projects."
        )
        next_steps.setWordWrap(True)
        next_steps.setObjectName("overviewNextSteps")

        layout.addWidget(next_steps)
        layout.addStretch()

        self.setStyleSheet(
            """
            #welcomeTitle {
                font-size: 16pt;
                font-weight: 650;
                color: #202a36;
            }

            #overviewNextSteps {
                color: #526171;
                padding: 10px 2px;
            }
            """
        )

    @staticmethod
    def _create_card(title: str, value: str) -> QFrame:
        """Create a simple information card."""

        card = QFrame()
        card.setObjectName("informationCard")
        card.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(7)

        heading = QLabel(title)
        heading.setStyleSheet("font-size: 10pt; font-weight: 650; color: #263647;")

        content = QLabel(value)
        content.setWordWrap(True)
        content.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )

        layout.addWidget(heading)
        layout.addWidget(content)

        card.setStyleSheet(
            """
            #informationCard {
                background-color: #ffffff;
                border: 1px solid #dfe4e9;
                border-radius: 8px;
            }
            """
        )

        return card
