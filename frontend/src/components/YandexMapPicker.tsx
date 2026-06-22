/* eslint-disable @typescript-eslint/no-explicit-any */
import { useEffect, useRef, useState } from 'react';

declare global {
  interface Window {
    ymaps: any;
    __ymapsPromise?: Promise<any>;
  }
}

const YANDEX_KEY = (import.meta.env.VITE_YANDEX_MAPS_API_KEY as string | undefined) || '';

/**
 * Загружаем Яндекс Карты JavaScript API один раз.
 * package.full — нужен для SuggestView (автокомплит адресов).
 */
function loadYmaps(): Promise<any> {
  if (window.__ymapsPromise) return window.__ymapsPromise;

  window.__ymapsPromise = new Promise((resolve, reject) => {
    if (!YANDEX_KEY) {
      reject(new Error('VITE_YANDEX_MAPS_API_KEY не задан'));
      return;
    }
    if (window.ymaps && window.ymaps.Map) {
      window.ymaps.ready(() => resolve(window.ymaps));
      return;
    }
    const script = document.createElement('script');
    script.src = `https://api-maps.yandex.ru/2.1/?apikey=${YANDEX_KEY}&lang=ru_RU&load=package.full`;
    script.async = true;
    script.onload = () => {
      try {
        window.ymaps.ready(() => resolve(window.ymaps));
      } catch (e) {
        reject(e);
      }
    };
    script.onerror = () => reject(new Error('Не удалось загрузить Яндекс Карты'));
    document.head.appendChild(script);
  });

  return window.__ymapsPromise;
}

export interface MapMarker {
  id?: string | number;
  lat: number;
  lng: number;
  title?: string;
  onClick?: () => void;
  active?: boolean;
}

export interface YandexMapPickerProps {
  lat?: number | null;
  lng?: number | null;
  showMarker?: boolean;
  markers?: MapMarker[];
  radiusKm?: number;
  readonly?: boolean;
  onPick?: (lat: number, lng: number) => void;
  height?: number | string;
  zoom?: number;
  showSearch?: boolean;
  onAddressFound?: (address: string, lat: number, lng: number) => void;
  approximate?: boolean;
}

const DEFAULT_CENTER: [number, number] = [55.7558, 37.6173];
const DEFAULT_ZOOM = 11;

export function YandexMapPicker({
  lat, lng,
  showMarker = true,
  markers,
  radiusKm,
  readonly = false,
  onPick,
  height = 360,
  zoom = DEFAULT_ZOOM,
  showSearch = false,
  onAddressFound,
  approximate = false,
}: YandexMapPickerProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<any>(null);
  const mainPlacemarkRef = useRef<any>(null);
  const extraPlacemarksRef = useRef<any[]>([]);
  const circleRef = useRef<any>(null);
  const suggestRef = useRef<any>(null);
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  const [state, setState] = useState<'loading' | 'ready' | 'error' | 'no-key'>(
    YANDEX_KEY ? 'loading' : 'no-key',
  );
  const [searchValue, setSearchValue] = useState('');
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searching, setSearching] = useState(false);

  // -------- init map --------
  useEffect(() => {
    if (state === 'no-key') return;
    let cancelled = false;

    loadYmaps()
      .then((ymaps) => {
        if (cancelled || !containerRef.current || mapRef.current) return;
        const center: [number, number] =
          typeof lat === 'number' && typeof lng === 'number' ? [lat, lng] : DEFAULT_CENTER;

        const map = new ymaps.Map(containerRef.current, {
          center,
          zoom,
          controls: ['zoomControl', 'geolocationControl'],
        }, {
          suppressMapOpenBlock: true,
        });
        mapRef.current = map;

        if (!readonly && onPick) {
          map.events.add('click', (e: any) => {
            const coords = e.get('coords');
            onPick(coords[0], coords[1]);
          });
        }

        if (showSearch && !readonly && searchInputRef.current) {
          try {
            suggestRef.current = new ymaps.SuggestView(searchInputRef.current, { results: 6 });
            suggestRef.current.events.add('select', (e: any) => {
              const item = e.get('item');
              if (item?.value) {
                setSearchValue(item.value);
                setTimeout(() => handleGeocode(item.value), 0);
              }
            });
          } catch (err) {
            // SuggestView недоступен — игнорируем, поиск останется через кнопку
            console.warn('SuggestView недоступен:', err);
          }
        }

        setState('ready');
      })
      .catch(() => {
        if (!cancelled) setState('error');
      });

    return () => {
      cancelled = true;
      if (suggestRef.current) {
        try { suggestRef.current.destroy(); } catch { /* ignore */ }
        suggestRef.current = null;
      }
      if (mapRef.current) {
        try { mapRef.current.destroy(); } catch { /* ignore */ }
        mapRef.current = null;
        mainPlacemarkRef.current = null;
        circleRef.current = null;
        extraPlacemarksRef.current = [];
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state]);

  // -------- main marker + view --------
  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== 'ready') return;

    const hasCoords = typeof lat === 'number' && typeof lng === 'number';

    if (hasCoords && showMarker && !approximate) {
      const coords: [number, number] = [lat as number, lng as number];
      if (mainPlacemarkRef.current) {
        mainPlacemarkRef.current.geometry.setCoordinates(coords);
      } else {
        mainPlacemarkRef.current = new window.ymaps.Placemark(
          coords,
          {},
          { preset: 'islands#blueDotIcon', draggable: !readonly && !!onPick },
        );
        if (!readonly && onPick) {
          mainPlacemarkRef.current.events.add('dragend', () => {
            const c = mainPlacemarkRef.current.geometry.getCoordinates();
            onPick(c[0], c[1]);
          });
        }
        map.geoObjects.add(mainPlacemarkRef.current);
      }
      map.setCenter(coords, Math.max(map.getZoom(), 13), { duration: 200 });
    } else if (mainPlacemarkRef.current) {
      map.geoObjects.remove(mainPlacemarkRef.current);
      mainPlacemarkRef.current = null;
    }
  }, [lat, lng, showMarker, readonly, onPick, approximate, state]);

  // -------- radius circle --------
  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== 'ready') return;

    if (circleRef.current) {
      map.geoObjects.remove(circleRef.current);
      circleRef.current = null;
    }
    const hasCoords = typeof lat === 'number' && typeof lng === 'number';
    const r =
      approximate && hasCoords && !radiusKm ? 1
      : (radiusKm || 0);
    if (hasCoords && r > 0) {
      circleRef.current = new window.ymaps.Circle(
        [[lat as number, lng as number], r * 1000],
        {},
        {
          fillColor: '#2563eb1a',
          strokeColor: '#2563eb',
          strokeWidth: 2,
          strokeOpacity: 0.9,
        },
      );
      map.geoObjects.add(circleRef.current);
    }
  }, [radiusKm, lat, lng, approximate, state]);

  // -------- extra markers --------
  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== 'ready') return;

    extraPlacemarksRef.current.forEach((pm) => map.geoObjects.remove(pm));
    extraPlacemarksRef.current = [];
    if (!markers) return;

    markers.forEach((m) => {
      const placemark = new window.ymaps.Placemark(
        [m.lat, m.lng],
        { hintContent: m.title || '' },
        { preset: m.active ? 'islands#redIcon' : 'islands#blueIcon' },
      );
      if (m.onClick) {
        placemark.events.add('click', m.onClick);
      }
      map.geoObjects.add(placemark);
      extraPlacemarksRef.current.push(placemark);
    });

    if (markers.length > 1) {
      try {
        map.setBounds(map.geoObjects.getBounds(), { checkZoomRange: true, zoomMargin: 30 });
      } catch { /* ignore */ }
    }
  }, [markers, state]);

  // -------- geocode --------
  const handleGeocode = async (q?: string) => {
    const query = (q ?? searchValue).trim();
    if (!query) return;
    setSearching(true);
    setSearchError(null);
    try {
      const ymaps = await loadYmaps();
      const result = await ymaps.geocode(query, { results: 1 });
      const first = result.geoObjects.get(0);
      if (!first) {
        setSearchError('Адрес не найден');
        return;
      }
      const coords = first.geometry.getCoordinates();
      const address = (typeof first.getAddressLine === 'function' ? first.getAddressLine() : null) || query;
      if (mapRef.current) {
        mapRef.current.setCenter(coords, 15, { duration: 250 });
      }
      if (onAddressFound) {
        onAddressFound(address, coords[0], coords[1]);
      } else if (onPick) {
        onPick(coords[0], coords[1]);
      }
    } catch (e) {
      console.error('geocode error:', e);
      setSearchError('Ошибка поиска адреса. Попробуйте более конкретный запрос.');
    } finally {
      setSearching(false);
    }
  };

  const styleHeight = typeof height === 'number' ? `${height}px` : height;

  if (state === 'no-key') {
    return (
      <div className="banner banner-warning" style={{ margin: 0 }}>
        Карта не настроена: укажите <code>VITE_YANDEX_MAPS_API_KEY</code> в <code>frontend/.env</code>.
      </div>
    );
  }

  return (
    <div className="map-box">
      {showSearch && !readonly && (
        <div className="map-search">
          <input
            ref={searchInputRef}
            value={searchValue}
            onChange={(e) => setSearchValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                handleGeocode();
              }
            }}
            placeholder="Город или адрес — например, «Москва, Тверская 7»"
          />
          <button type="button" onClick={() => handleGeocode()} disabled={searching}>
            {searching ? '…' : 'Найти'}
          </button>
        </div>
      )}
      {searchError && (
        <div className="error" style={{ marginBottom: 8 }}>{searchError}</div>
      )}
      <div
        ref={containerRef}
        style={{ width: '100%', height: styleHeight, borderRadius: 12, overflow: 'hidden', border: '1px solid var(--border)' }}
      />
      {state === 'loading' && (
        <div className="muted" style={{ marginTop: 8, fontSize: 13 }}>Загружаем карту…</div>
      )}
      {state === 'error' && (
        <div className="error" style={{ marginTop: 8 }}>
          Не удалось загрузить Яндекс Карты. Проверьте ключ API и интернет-соединение.
        </div>
      )}
    </div>
  );
}
