# VianuCTF 2026 Quals – Geosint Q4 – working notes

## Task
Two Street View frames: (A) quiet village road with fences, (B) street toward a concrete water tower.
Flag: `Vianu_CTF{Village_One,Village_Two,Route_Number}`.
Organizer confirmed format on Discord: `Vianu_CTF{Urziceni,Cosereni,026}` is a valid *format*
(Urziceni first, ASCII names, underscores for spaces, 3-digit route with leading zero).

## Confirmed
- Water tower frame = **Urziceni**, Strada Gării, pano `68fR2grVkeGPvtGd0oqwTw`
  (44.719163, 26.643046), July 2023, next to the bus station.

## Rejected flags (told wrong)
- `Vianu_CTF{Urziceni,Ciocarlia,019}`
- `Vianu_CTF{Urziceni,Ion_Roata,030}`
- `Vianu_CTF{Urziceni,Cosereni,026}`
- Malu_Rosu 030 (old numbering, both orders), Ciocarlia 026 (old), Ion_Roata 033 (old), Cosereni 023 (old)

## Routes touching Urziceni
New programme 2023–2032 (stops from fare table, tarife_2025.txt):
- 018 Urziceni, F-ca de Zahăr, Bărbulești, Armășești, Nenișori, Malu Roșu
- 019 Urziceni, Cotorca, Ciocârlia
- 020 Urziceni, Bărbulești, Armășești, Jilavele
- 021 Urziceni, Bărbulești, Jilavele, Adâncata, Patru Frați
- 022 Urziceni, Jilavele, Moldoveni
- 023 Urziceni, Bărbulești, Armășești, Jilavele, Patru Frați, Maia, Rădulești
- 024 Urziceni, Coșereni, Sintești, Borănești, Speteni, Bărcănești, Condeești, Ulești, Pandurii de Jos, Frumușica, Panduri, Bratia, Axintele, Bărbătescu
- 025 Urziceni, Coșereni, Sintești, Borănești, Bărcănești, Condeești, Axintele, Horia
- 026 Urziceni, Coșereni
- 027 Urziceni, Coșereni, Movilița, Roșiori, Drăgoești
- 028 Urziceni, Coșereni, Movilița, Sinești
- 029 Urziceni, Manasia, Gârbovi
- 030 Urziceni, Manasia, Alexeni, Broșteni, Ion Roată, Malu, Sfântu Gheorghe, Balaciu
- 031 Urziceni, Manasia, Gârbovi, Valea Măcrișului, Grindași
- 032 Urziceni, Manasia, Gârbovi, Grindu
- 041 Fierbinți, Dridu, Jilavele, Urziceni

Old programme 2014–2022 (program_2014_2022.txt): 023 Coșereni, 024 Axintele–Bărbătescu,
025 Axintele, 026 Ciocârlia, 027 Jilavele–Moldoveni, 028 Fierbinți, 029 Jilavele,
030 Malu Roșu–Urziceni, 031 Gârbovi, 032 Grindași, 033 Ion Roată, 037 Sălcioara,
040 Adâncata–Patru Frați, 041 Coșereni–Horia, 042 Movilița–Dridu, 043 Drăgoești, 044 Sinești, 047 Grindu.

## Searched with no match (SIFT+RANSAC inliers; true match >20, noise ≤14)
Dense (~10 m) Street View sweeps, radius 2.5 km around each village centroid:
- Spring 2023 (Apr/May): all ~30 villages above.
- Jun–Oct 2023: the 10 original route-end villages + Valea Măcrișului, Manasia, Ciocârlia.
- 2009–2022 (Apr–Jun): 28 villages.
Results in match_results.txt. Highest scores were checked visually: none matched.

## Open ideas
- Corridor sweep: roads between villages outside the 2.5 km radii (corridor.py).
- Image 5 may not be on these routes, or "Village_One" may not be Urziceni.

## Method
- `sv.py`: SingleImageSearch RPC (maps.googleapis.com $rpc MapsJsInternalService).
- GetMetadata RPC gives same-sequence neighbour nodes (~10 m) → dense_*.py BFS.
- Tiles: streetviewpixels-pa.googleapis.com/v1/tile?cb_client=apiv3 (no referer).
- `fast.py`: SIFT on z1 (1024x512) pano band vs lower half of target image.
