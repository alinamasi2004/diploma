/**
 * Тонкий wrapper над YandexMapPicker.
 * Сохраняет старый интерфейс MapPicker, который используется на страницах.
 *
 * Старые `popup: '<html>'` больше не поддерживаются — popup мы заменили
 * на onMarkerClick + React state (см. AvailableOrdersPage).
 */
import { YandexMapPicker, type YandexMapPickerProps, type MapMarker } from './YandexMapPicker';

export type { MapMarker };

export interface MapPickerProps extends Omit<YandexMapPickerProps, 'markers'> {
  markers?: MapMarker[];
}

export function MapPicker(props: MapPickerProps) {
  return <YandexMapPicker {...props} />;
}
