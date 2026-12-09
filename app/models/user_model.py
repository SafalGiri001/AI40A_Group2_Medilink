from app.models.base_model import BaseModel


class UserModel(BaseModel):

    @property
    def table(self):
        return "users"
