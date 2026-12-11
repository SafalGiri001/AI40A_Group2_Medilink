from app.models.base_model import BaseModel


class TraumaCenterModel(BaseModel):
    """A trauma center shown on the interactive map."""

    @property
    def table(self):
        """Tell BaseModel which table to use (overrides the abstract one)."""
        return "trauma_centers"
