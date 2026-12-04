# Backend (Python)

Odbiera wiadomości z węzłów przez dongle USB, zapisuje je w SQLite i podaje frontendowi przez HTTP.
Schemat całości: [diagrams/architecture.pdf](../diagrams/architecture.pdf)
(strona 1: architektura, strona 2: baza danych).

## Uruchomienie

    pixi run app      # strona i API: http://127.0.0.1:8000
    pixi run test     # testy

Ustawienia są w `settings.yaml` (port dongla, środek mapy, progi, baza, serwer). Zmiany działają po restarcie.

## Pliki

| Plik | Co robi |
|---|---|
| `__main__.py` | Start: wczytuje ustawienia, uruchamia odbiór z dongla w tle i serwer HTTP. |
| `config.py` | Wczytuje i sprawdza `settings.yaml`. |
| `dongle.py` | Czyta port USB i dzieli bajty na pakiety po 20 ms ciszy. Po zerwaniu łączy się ponownie co 5 s. |
| `message.py` | Pakiet 14 bajtów → `Message` (węzeł, numer, dym, płomień, temperatura, bateria, błędy). |
| `rules.py` | Poziom zagrożenia 1–5 z pomiarów. Nie używa USB ani bazy, więc łatwo go testować. |
| `hex_map.py` | GPS → sześciokąt, cała siatka i liczby do panelu (te same wzory co `src/hex-map.js`). |
| `storage.py` | SQLite: tabele `nodes` (węzły) i `readings` (pomiary). |
| `service.py` | Łączy wszystko: odrzuca powtórki, zapisuje pomiary, liczy strefy, rejestruje węzły. |
| `api.py` | Serwer HTTP: `/api/...` i pliki strony (tylko `index.html`, `style.css`, `src/`). |

Testy są w `tests/`, po jednym pliku na moduł. `conftest.py` ma własne ustawienia testowe,
więc zmiany w `settings.yaml` nie psują testów.

## Droga wiadomości

1. `dongle.py` odbiera pakiet i przekazuje go do `service.on_packet`.
2. `message.decode` zamienia bajty na `Message`. Powtórka (ten sam węzeł i numer w ciągu 120 s) jest odrzucana.
3. `storage.py` zapisuje pomiar w tabeli `readings`.
4. Gdy przeglądarka pyta o mapę (co 5 s), `service.zones` liczy poziom każdego węzła z jego ostatnich
   pomiarów (`rules.py`), a `hex_map.py` składa z tego siatkę i panel.

## API

| Adres | Odpowiedź |
|---|---|
| `GET /api/health` | czy backend działa i czy dongle jest podłączony |
| `GET /api/config` | środek mapy, pole sześciokąta, promień siatki, nazwy poziomów |
| `GET /api/zones` | strefy z węzłami, cała siatka i panel (tego używa mapa) |
| `GET /api/grid`, `GET /api/summary` | sama siatka i panel albo sam panel |
| `GET /api/nodes/7` | węzeł 7: miejsce na mapie, poziom z powodem, ostatni pomiar |
| `POST /api/nodes` | rejestracja węzła z telefonu: `{"node_id": 7, "lat": 50.06, "lon": 19.91, "name": "N07"}` |

## Baza danych

Plik `data/forest_fire.db` (w `.gitignore`, każdy ma swój). Tworzy się sam przy pierwszym starcie.

- `nodes`: jeden wiersz na węzeł (numer z QR, nazwa, GPS, sześciokąt, kiedy zainstalowany).
- `readings`: jeden wiersz na każdą wiadomość z węzła.
- Poziomów i stref nie zapisujemy, bo liczymy je na bieżąco z pomiarów.
- Kopia zapasowa: zatrzymaj program i skopiuj plik.
- Gdy zmienia się kolumna w tabeli, na razie wystarczy usunąć plik (to prototyp).

Propozycja do ustalenia z zespołem (strona 2 w PDF):

- tabela `events` ze zmianami poziomu, czyli alarmy i historia pożarów;
- usuwanie pomiarów starszych niż 30 dni;
- kolumna `removed_at` w `nodes` i `ttl` w `readings`.
