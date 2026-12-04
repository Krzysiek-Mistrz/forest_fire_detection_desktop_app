"""Backend: odbiera dane z dongla, liczy strefy i podaje je frontendowi przez API.

Uruchomienie: pixi run app  (czyli python -m backend, start jest w __main__.py)

Droga jednej wiadomości:
    dongle.py   bajty z USB, w osobnym wątku
    message.py  bajty → Message (format wiadomości z węzła)
    service.py  zapisuje pomiar (storage.py) i liczy poziom węzła (rules.py)
    hex_map.py  GPS → sześciokąt, cała siatka i liczby do panelu
    api.py      HTTP: API i pliki strony
Ustawienia: config.py czyta settings.yaml.
"""
