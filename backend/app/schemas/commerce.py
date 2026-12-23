from pydantic import BaseModel, Field


class AddToCartRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=20)
    quantity: int = Field(default=1, ge=1, le=99)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=99)


class PreviewOrderRequest(BaseModel):
    delivery_address: str | None = Field(default=None, max_length=500)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=1, max_length=100)
    confirm_high_value: bool = False


class CancelOrderRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
