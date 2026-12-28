# Análisis NLP de los discursos de Fidel Castro (1959–2008)

Contraste longitudinal por décadas sobre los dos corpus limpios del proyecto:
- **Español (`discursos_fidel.sqlite`, `cuba.cu`):** 1.135 discursos y *Reflexiones* (`1959-01-01` a `2008-02-22`).
- **Inglés (`discursos_fidel_en.sqlite`, LANIC/FBIS):** 1.840 textos directos (`1.366 speech` + `474 interview`, `1959-01-03` a `1996-10-04`), excluyendo 448 cables/resúmenes en tercera persona (`report_3p`) para no distorsionar la voz directa.

Todas las frecuencias de conceptos están **normalizadas por cada 10.000 palabras** para evitar sesgos derivados de la distinta cantidad o longitud de discursos por época.

---

## 1. Evolución estilométrica y cobertura por década

![Cobertura anual ES vs EN](figures/01_corpus_coverage_es_vs_en.png)

### Corpus en español (1959–2008)

| Década | Discursos | Palabras totales | Media palabras/discurso | Mediana | Vocabulario único / 50k tokens |
|---|---:|---:|---:|---:|---:|
| 1959-1969 | 328 | 2,906,439 | 8,861.1 | 8,170.5 | 10,438 |
| 1970-1979 | 225 | 1,119,964 | 4,977.6 | 4,015.0 | 10,585 |
| 1980-1989 | 111 | 976,231 | 8,794.9 | 7,950.0 | 10,816 |
| 1990-1999 | 207 | 1,395,731 | 6,742.7 | 5,529.0 | 11,122 |
| 2000-2008 | 264 | 799,508 | 3,028.4 | 1,518.0 | 12,313 |

### Corpus en inglés directo (`speech` + `interview`, 1959–1996)

| Década | Documentos | Palabras totales | Media palabras/doc | Mediana | Vocabulario único / 50k tokens |
|---|---:|---:|---:|---:|---:|
| 1959-1969 | 288 | 1,914,730 | 6,648.4 | 5,449.0 | 7,642 |
| 1970-1979 | 438 | 1,219,001 | 2,783.1 | 1,213.5 | 7,563 |
| 1980-1989 | 685 | 2,025,081 | 2,956.3 | 812.0 | 7,310 |
| 1990-1996 | 429 | 1,351,786 | 3,151.0 | 1,692.0 | 7,355 |

---

## 2. Mapa de conceptos por década (español, 1959–2008)

![Mapa de calor de conceptos](figures/02_concepts_heatmap_es.png)

| Bloque | Concepto | 1959–69 | 1970–79 | 1980–89 | 1990–99 | 2000–08 | Década pico |
|---|---|---:|---:|---:|---:|---:|---|
| Ideología | Revolución | 70.5 | 51.7 | 33.4 | 25.6 | 17.8 | **1959-1969** |
| Ideología | Socialismo y comunismo | 8.3 | 20.9 | 21.8 | 15.2 | 5.6 | **1980-1989** |
| Ideología | Imperialismo / Yanqui | 20.4 | 24.2 | 14.0 | 6.8 | 2.6 | **1970-1979** |
| Ideología | Capitalismo y neoliberalismo | 2.4 | 6.7 | 8.9 | 8.1 | 3.1 | **1980-1989** |
| Ideología | Libertad | 3.6 | 2.4 | 1.5 | 2.3 | 3.4 | **1959-1969** |
| Ideología | Democracia | 2.5 | 1.7 | 2.0 | 2.5 | 2.8 | **2000-2008** |
| Ideología | Patria y soberanía | 13.2 | 14.2 | 8.3 | 9.5 | 8.4 | **1970-1979** |
| Geopolítica | Estados Unidos | 9.1 | 9.8 | 13.6 | 22.6 | 41.2 | **2000-2008** |
| Geopolítica | Bloqueo / Embargo | 1.1 | 2.5 | 2.0 | 5.4 | 3.4 | **1990-1999** |
| Geopolítica | URSS y campo socialista | 2.8 | 12.9 | 9.3 | 12.2 | 4.5 | **1970-1979** |
| Geopolítica | América Latina y Caribe | 7.3 | 16.9 | 18.6 | 13.7 | 18.0 | **1980-1989** |
| Geopolítica | Internacionalismo y Tercer Mundo | 3.6 | 28.2 | 18.8 | 11.8 | 12.3 | **1970-1979** |
| Economía | Reforma agraria y campo | 24.5 | 10.6 | 11.3 | 8.2 | 2.8 | **1959-1969** |
| Economía | Azúcar y zafra | 19.5 | 15.0 | 12.5 | 13.0 | 4.9 | **1959-1969** |
| Economía | Trabajo y clase obrera | 46.0 | 48.3 | 33.1 | 18.6 | 11.2 | **1970-1979** |
| Economía | Deuda externa y FMI/BM | 0.2 | 0.6 | 7.7 | 3.2 | 3.2 | **1980-1989** |
| Economía | Período Especial y energía | 2.9 | 9.2 | 9.4 | 16.8 | 13.1 | **1990-1999** |
| Economía | Turismo y divisas | 4.1 | 4.0 | 10.1 | 14.0 | 16.1 | **2000-2008** |
| Sociedad | Educación y escuelas | 32.6 | 49.4 | 33.0 | 22.7 | 35.4 | **1970-1979** |
| Sociedad | Salud y medicina | 9.7 | 14.9 | 43.8 | 24.7 | 26.3 | **1980-1989** |
| Sociedad | Ciencia y biotecnología | 5.5 | 5.7 | 9.3 | 13.6 | 9.5 | **1990-1999** |
| Sociedad | Juventud y estudiantes | 17.6 | 26.9 | 20.4 | 11.1 | 15.3 | **1970-1979** |
| Sociedad | Mujeres | 5.3 | 6.3 | 7.8 | 3.5 | 3.0 | **1980-1989** |
| Defensa | Defensa, armas y guerra | 20.1 | 19.5 | 24.4 | 19.2 | 23.1 | **1980-1989** |
| Defensa | Paz y desarme nuclear | 3.0 | 2.9 | 7.7 | 3.6 | 5.0 | **1980-1989** |
| Defensa | Terrorismo y exilio/Miami | 3.3 | 2.4 | 2.0 | 3.9 | 16.3 | **2000-2008** |
| Movilización | Pueblo y masas | 74.0 | 58.7 | 31.0 | 26.6 | 26.8 | **1959-1969** |
| Movilización | Compañeros / Comrades | 12.7 | 15.0 | 10.5 | 8.2 | 3.5 | **1970-1979** |
| Movilización | Consignas (Patria/Socialismo o Muerte) | 1.7 | 2.9 | 2.0 | 2.6 | 1.6 | **1970-1979** |
| Agenda global | Globalización | 0.0 | 0.0 | 0.0 | 1.3 | 1.0 | **1990-1999** |
| Agenda global | Medio ambiente y clima | 0.1 | 0.4 | 0.6 | 1.7 | 4.7 | **2000-2008** |
| Agenda global | Derechos humanos | 0.1 | 0.3 | 0.4 | 0.9 | 1.4 | **2000-2008** |
| Agenda global | Religión, Iglesia y Papa | 1.8 | 1.4 | 1.2 | 5.8 | 3.2 | **1990-1999** |
| Agenda tardía (ES) | Batalla de Ideas | 0.1 | 0.0 | 0.0 | 0.3 | 4.4 | **2000-2008** |
| Agenda tardía (ES) | Chávez / ALBA | 0.0 | 0.0 | 0.1 | 0.2 | 3.9 | **2000-2008** |
| Agenda tardía (ES) | Iraq / Posada Carriles | 0.0 | 0.1 | 0.1 | 0.4 | 4.2 | **2000-2008** |

![Evolución ideológica y geopolítica](figures/03_ideology_geopolitics_trends_es.png)

![Ciclos económicos y estado social](figures/04_economy_society_trends_es.png)

---

## 3. Contraste Español (`cuba.cu`) vs Inglés (`LANIC/FBIS`), 1959–1996

![Contraste ES vs EN](figures/05_es_vs_en_comparison_1959_1996.png)

### Correlación temporal y efecto de género (`interview` vs `speech` en inglés)

| Concepto | ES /10k (59–96) | EN /10k (59–96) | Correlación anual *r* | EN `speech` /10k | EN `interview` /10k | Ratio entrevista/discurso |
|---|---:|---:|---:|---:|---:|---:|
| Deuda externa y FMI/BM | 1.9 | 3.4 | 0.97 | 1.9 | 8.4 | 4.54x |
| Derechos humanos | 0.3 | 0.4 | 0.63 | 0.2 | 0.9 | 3.72x |
| Religión, Iglesia y Papa | 2.1 | 2.2 | 0.14 | 1.4 | 4.8 | 3.37x |
| Estados Unidos | 10.6 | 15.9 | 0.69 | 12.4 | 27.0 | 2.18x |
| América Latina y Caribe | 11.5 | 17.2 | 0.89 | 13.7 | 28.6 | 2.09x |
| Bloqueo / Embargo | 2.2 | 3.1 | 0.93 | 2.6 | 4.7 | 1.81x |
| Democracia | 2.3 | 2.8 | 0.87 | 2.4 | 4.0 | 1.72x |
| URSS y campo socialista | 7.7 | 11.2 | 0.76 | 10.2 | 14.6 | 1.43x |
| Turismo y divisas | 6.4 | 5.6 | 0.75 | 5.2 | 6.8 | 1.32x |
| Medio ambiente y clima | 0.4 | 1.5 | 0.62 | 1.4 | 1.6 | 1.12x |
| Capitalismo y neoliberalismo | 5.4 | 5.7 | 0.74 | 5.5 | 6.1 | 1.09x |
| Paz y desarme nuclear | 3.8 | 4.8 | 0.65 | 4.7 | 5.1 | 1.08x |
| Internacionalismo y Tercer Mundo | 11.9 | 14.5 | 0.84 | 14.7 | 14.0 | 0.96x |
| Socialismo y comunismo | 14.7 | 17.1 | 0.79 | 17.4 | 16.2 | 0.93x |
| Libertad | 2.7 | 1.7 | 0.70 | 1.8 | 1.6 | 0.92x |
| Salud y medicina | 18.0 | 20.5 | 0.81 | 21.0 | 18.8 | 0.89x |
| Terrorismo y exilio/Miami | 2.7 | 2.1 | 0.80 | 2.2 | 1.9 | 0.87x |
| Defensa, armas y guerra | 20.4 | 21.6 | 0.74 | 22.3 | 19.3 | 0.87x |
| Pueblo y masas | 57.8 | 55.7 | 0.81 | 57.5 | 49.7 | 0.86x |
| Período Especial y energía | 8.0 | 9.3 | 0.95 | 9.7 | 8.3 | 0.86x |
| Azúcar y zafra | 17.5 | 16.5 | 0.90 | 17.6 | 13.0 | 0.73x |
| Ciencia y biotecnología | 7.9 | 9.7 | 0.78 | 10.5 | 7.2 | 0.69x |
| Revolución | 55.1 | 42.5 | 0.94 | 46.3 | 30.2 | 0.65x |
| Patria y soberanía | 12.3 | 7.9 | 0.88 | 8.6 | 5.5 | 0.65x |
| Globalización | 0.0 | 0.0 | 0.84 | 0.0 | 0.0 | 0.64x |
| Juventud y estudiantes | 19.1 | 16.8 | 0.84 | 18.4 | 11.4 | 0.62x |
| Compañeros / Comrades | 12.5 | 9.7 | 0.81 | 10.7 | 6.4 | 0.60x |
| Mujeres | 5.8 | 5.4 | 0.92 | 5.9 | 3.6 | 0.60x |
| Trabajo y clase obrera | 41.2 | 42.0 | 0.85 | 46.9 | 26.2 | 0.56x |
| Reforma agraria y campo | 17.6 | 14.4 | 0.76 | 16.2 | 8.6 | 0.53x |
| Educación y escuelas | 35.1 | 36.4 | 0.72 | 41.2 | 20.9 | 0.51x |
| Imperialismo / Yanqui | 18.6 | 15.2 | 0.88 | 17.5 | 7.7 | 0.44x |
| Consignas (Patria/Socialismo o Muerte) | 2.3 | 1.8 | 0.68 | 2.2 | 0.8 | 0.34x |

### Sesgo de traducción: *bloqueo* (ES) vs *blockade* / *embargo* (EN)

| Década | ES `bloqueo` | ES `embargo` | % `bloqueo` (ES) | EN `blockade` | EN `embargo` | % `blockade` (EN) |
|---|---:|---:|---:|---:|---:|---:|
| 1959-1969 | 295 | 29 | 91.0 % | 249 | 36 | 87.4 % |
| 1970-1979 | 279 | 5 | 98.2 % | 426 | 15 | 96.6 % |
| 1980-1989 | 196 | 3 | 98.5 % | 362 | 42 | 89.6 % |
| 1990-1999 | 722 | 30 | 96.0 % | 659 | 222 | 74.8 % |
| 2000-2008 | 257 | 13 | 95.2 % | — | — | — |

---

## 4. Presidentes de EE. UU. y figuras históricas (español, 1959–2008)

![Presidentes de EE. UU. y figuras](figures/06_us_presidents_and_figures_es.png)

| Figura | 1959–69 | 1970–79 | 1980–89 | 1990–99 | 2000–08 | Total |
|---|---:|---:|---:|---:|---:|---:|
| Kennedy | 186 | 37 | 8 | 18 | 26 | **275** |
| Nixon | 17 | 87 | 0 | 9 | 34 | **147** |
| Carter | 0 | 4 | 3 | 10 | 26 | **43** |
| Reagan | 0 | 1 | 131 | 29 | 55 | **216** |
| Clinton | 0 | 0 | 0 | 156 | 68 | **224** |
| Bush | 0 | 0 | 8 | 26 | 402 | **436** |
| José Martí | 173 | 152 | 100 | 256 | 200 | **881** |
| Che Guevara | 279 | 225 | 202 | 157 | 50 | **913** |
| Lenin | 63 | 244 | 71 | 76 | 35 | **489** |
| Gorbachov | 0 | 0 | 43 | 14 | 14 | **71** |
| Allende | 4 | 120 | 55 | 19 | 36 | **234** |
| Hugo Chávez | 2 | 0 | 7 | 15 | 164 | **188** |

---

## 5. Vocabulario distintivo por década (*log-odds*)

### Español (`cuba.cu`)

- **1959-1969**
  - *Unigramas:* pueblo, revolución, enemigos, revolucionario, pesos, patria, obreros, campesinos, hombres, caña, intereses, leche
  - *Bigramas:* gobierno revolucionario, reforma agraria, pueblo pueblo, revolución revolución, pueblo cuba, enemigos revolución, criminales guerra, pequeños agricultores
- **1970-1979**
  - *Unigramas:* nam, viet, escuelas, movimiento, chile, fábrica, secundarias, pioneros, construcción, angola, brigadas, solidaridad
  - *Bigramas:* viet nam, pueblo viet, pueblo soviético, escuelas secundarias, movimiento obrero, pueblo chileno, secundarias básicas, estudio trabajo
- **1980-1989**
  - *Unigramas:* deuda, países, hospital, nicaragua, microbrigadas, salud, contingente, socialistas, área, médicos, calidad, hospitales
  - *Bigramas:* países socialistas, países mundo, carrera armamentista, países subdesarrollados, médico familia, países capitalistas, económico internacional, terapia intensiva
- **1990-1999**
  - *Unigramas:* especial, período, mundo, gente, combustible, papa, urss, bloqueo, científicos, socialismo, unidos, países
  - *Bigramas:* período especial, estados unidos, campo socialista, asamblea nacional, socialismo muerte, muerte patria, naciones unidas, fondo monetario
- **2000-2008**
  - *Unigramas:* estados, unidos, presidente, cuba, bush, terrorismo, terrorista, terroristas, venezuela, posada, fidel, dólares
  - *Bigramas:* estados unidos, fidel castro, posada carriles, gobierno estados, castro ruz, batalla ideas, presidente estados, pueblo norteamericano

### Inglés (`LANIC/FBIS`, `speech` + `interview`)

- **1959-1969**
  - *Unigramas:* revolution, revolutionary, people, cane, enemies, men, coffee, imperialists, nation, government, interests, reform
  - *Bigramas:* revolutionary government, agrarian reform, people cuba, sugar cane, people people, small farmers, enemies revolution, yankee imperialism
- **1970-1979**
  - *Unigramas:* chilean, chile, vietnam, vietnamese, schools, struggle, solidarity, school, fraternal, gdr, revolutionary, soviet
  - *Bigramas:* vietnamese people, central committee, prime minister, chilean people, secondary schools, soviet people, fidel castro, labor movement
- **1980-1989**
  - *Unigramas:* debt, countries, nicaragua, hospital, doctors, medical, construction, projects, commander, health, project, contingent
  - *Bigramas:* central america, world countries, foreign debt, commander chief, el salvador, child care, care centers, economic order
- **1990-1996**
  - *Unigramas:* special, fuel, period, tourism, candidates, hotel, socialism, ussr, vote, world, research, difficult
  - *Bigramas:* special period, socialist bloc, research centers, pan american, socialism death, american games, food program, death fatherland

---

## 6. Principales co-ocurrencias conceptuales (español, correlación a nivel de discurso)

| Concepto A | Concepto B | Correlación *r* |
|---|---|---:|
| Socialismo y comunismo | URSS y campo socialista | 0.553 |
| Estados Unidos | Terrorismo y exilio/Miami | 0.470 |
| Imperialismo / Yanqui | Pueblo y masas | 0.467 |
| Revolución | Pueblo y masas | 0.466 |
| Patria y soberanía | Pueblo y masas | 0.465 |
| Terrorismo y exilio/Miami | Iraq / Posada Carriles | 0.451 |
| Educación y escuelas | Juventud y estudiantes | 0.427 |
| Revolución | Imperialismo / Yanqui | 0.421 |
| Imperialismo / Yanqui | Internacionalismo y Tercer Mundo | 0.406 |
| Socialismo y comunismo | Capitalismo y neoliberalismo | 0.405 |
| Defensa, armas y guerra | Paz y desarme nuclear | 0.386 |
| América Latina y Caribe | Chávez / ALBA | 0.360 |
| Socialismo y comunismo | Imperialismo / Yanqui | 0.340 |
| Estados Unidos | Iraq / Posada Carriles | 0.334 |
| Internacionalismo y Tercer Mundo | Pueblo y masas | 0.326 |
