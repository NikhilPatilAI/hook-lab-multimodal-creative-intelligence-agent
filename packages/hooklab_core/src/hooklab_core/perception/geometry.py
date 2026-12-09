"""Frame geometry in normalized coordinates (0 to 1, origin top left), so it survives resizing."""

from __future__ import annotations

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BBox(BaseModel):
    """An axis aligned box in normalized frame coordinates."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    x0: float = Field(ge=0.0, le=1.0)
    y0: float = Field(ge=0.0, le=1.0)
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.x0 > self.x1:
            raise ValueError("x0 must not exceed x1")
        if self.y0 > self.y1:
            raise ValueError("y0 must not exceed y1")
        return self

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def area(self) -> float:
        return self.width * self.height

    @classmethod
    def from_pixels(
        cls, x0: float, y0: float, x1: float, y1: float, *, width: int, height: int
    ) -> BBox:
        """Build from pixel corners, clipping to the frame."""

        def clip(v: float) -> float:
            return min(1.0, max(0.0, v))

        nx0, nx1 = sorted((clip(x0 / width), clip(x1 / width)))
        ny0, ny1 = sorted((clip(y0 / height), clip(y1 / height)))
        return cls(x0=nx0, y0=ny0, x1=nx1, y1=ny1)
