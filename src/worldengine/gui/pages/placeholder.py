"""Shared placeholder page for workflows scheduled in later milestones."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QVBoxLayout,
    QWidget,
)


class PlaceholderPage(QWidget):
    """Describe an upcoming workflow without implying it is implemented."""

    def __init__(
        self,
        *,
        title: str,
        description: str,
        milestone: str,
    ) -> None:
        super().__init__()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setObjectName("placeholderCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 24)
        card_layout.setSpacing(14)

        heading = QLabel(title)
        heading.setStyleSheet("font-size: 20px; font-weight: 650; color: #263647;")

        body = QLabel(description)
        body.setWordWrap(True)

        status = QLabel(f"Planned for {milestone}")
        status.setObjectName("milestoneLabel")

        card_layout.addWidget(heading)
        card_layout.addWidget(body)
        card_layout.addWidget(status)
        card_layout.addStretch()

        card.setStyleSheet(
            """
            #placeholderCard {
                background-color: #ffffff;
                border: 1px solid #dfe4e9;
                border-radius: 8px;
            }

            #milestoneLabel {
                color: #526171;
                font-weight: 600;
                padding-top: 12px;
            }
            """
        )

        layout.addWidget(card)
        layout.addStretch()
