from typing import List, Optional
from pydantic import BaseModel, Field

class ItemModel(BaseModel):
    """
    Modelo de datos que representa un artículo extraído de Goofish.
    Los campos corresponden exactamente a las columnas esperadas en el archivo CSV final.
    """
    URL: str = Field(description="URL original del artículo en Goofish")
    ITEM_ID: str = Field(description="ID único del artículo")
    CATEGORY_ID: Optional[str] = Field(default=None, description="ID de la categoría del artículo")
    TITLE: Optional[str] = Field(default=None, description="Título o descripción abreviada del artículo")
    IMAGES: Optional[List[str]] = Field(default=None, description="Lista de URLs de las imágenes del artículo")
    SOLD_PRICE: Optional[float] = Field(default=None, description="Precio de venta del artículo")
    BROWSE_COUNT: Optional[int] = Field(default=None, description="Cantidad de visualizaciones del artículo")
    WANT_COUNT: Optional[int] = Field(default=None, description="Cantidad de usuarios que desean el artículo")
    COLLECT_COUNT: Optional[int] = Field(default=None, description="Cantidad de usuarios que guardaron el artículo")
    QUANTITY: Optional[int] = Field(default=None, description="Cantidad disponible del artículo")
    GMT_CREATE: Optional[str] = Field(default=None, description="Fecha de creación o publicación del artículo")
    SELLER_ID: Optional[str] = Field(default=None, description="ID del vendedor")
