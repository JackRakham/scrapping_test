# Feature: Item Model

## Descripción General
Este modelo define la estructura final esperada para cada registro extraído de Goofish y almacenado en el dataset (archivo CSV). Utiliza `Pydantic` para garantizar la consistencia, el tipado de los datos y facilitar la validación post-scraping.

## Archivos Involucrados
- `docs/model/item.py`: Definición de la clase `ItemModel`.

## Estructura de Datos (ItemModel)
La función de scraping (`scrape_pdp`) debe retornar un diccionario que coincida con estos campos:

| Campo           | Tipo               | Descripción                                                                 |
|-----------------|--------------------|-----------------------------------------------------------------------------|
| `URL`           | `str`              | URL original del artículo en Goofish. (Requerida)                           |
| `ITEM_ID`       | `str`              | ID único del artículo. (Requerido)                                          |
| `CATEGORY_ID`   | `str` (Opcional)   | ID de la categoría a la que pertenece el artículo.                          |
| `TITLE`         | `str` (Opcional)   | Título del artículo o breve descripción generada por el vendedor.           |
| `IMAGES`        | `List[str]` (Opc)  | Lista de URLs asociadas a las imágenes del producto.                        |
| `SOLD_PRICE`    | `float` (Opcional) | Precio de venta final o listado.                                            |
| `BROWSE_COUNT`  | `int` (Opcional)   | Contador de visualizaciones registradas en la plataforma para este ítem.    |
| `WANT_COUNT`    | `int` (Opcional)   | Número de usuarios interesados ("lo quiero").                               |
| `COLLECT_COUNT` | `int` (Opcional)   | Número de usuarios que agregaron el artículo a sus favoritos/colecciones.   |
| `QUANTITY`      | `int` (Opcional)   | Cantidad disponible en stock.                                               |
| `GMT_CREATE`    | `str` (Opcional)   | Timestamp o fecha en la que se creó la publicación.                         |
| `SELLER_ID`     | `str` (Opcional)   | Identificador único del vendedor.                                           |

## Consideraciones de Escalabilidad
- **Pydantic Validation:** Todos los campos, excepto `URL` y `ITEM_ID` son opcionales (`Optional`), por lo que el scraper no fallará catastróficamente si algún campo desaparece de la respuesta del servidor en el futuro (escalabilidad y resiliencia).
- **Extensión futura:** Si en el futuro surge la necesidad de enviar los datos mediante una API REST o guardarlos en una base de datos documental (como MongoDB), usar `ItemModel.model_dump()` facilitará enormemente la conversión.
