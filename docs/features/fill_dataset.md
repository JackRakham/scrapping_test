# Feature: Fill Dataset

## Descripción General
Este proceso lee datos desde un archivo `.csv` local (`data/goofish_urls.csv`) mediante pandas, diseñado para poder ser escalable y procesar múltiples archivos si se requiere. La función principal funciona como orquestador para futuras actualizaciones donde se agreguen funciones como validación, descarga e inserción en base de datos.

## Archivos Involucrados
- `fill_dataset.py`: Contiene la lógica para localizar y cargar el CSV.

## Funciones Principales
- `load_dataset_urls(file_path)`: Carga el archivo en un `pd.DataFrame`, cuenta con control de errores por si el archivo no es encontrado o está corrupto.
- `main()`: Define la ruta estática y dispara el pipeline base.

## Consideraciones de Escalabilidad
- **Manejo de rutas:** Utiliza `os.path.join` para prevenir errores de sistema operativo.
- **Tipado y Logging:** Se ha incorporado logging y tipado estricto `Optional[pd.DataFrame]` para simplificar la depuración si otro componente consume la función `load_dataset_urls()`.
