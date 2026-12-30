<p align="center">
  <img src="custom_components/zapny_yardforce/brand/icon@2x.png" width="128" alt="Zapny Yardforce">
</p>

<h1 align="center">Zapny Yardforce</h1>

<p align="center">
  <a href="https://github.com/zapny-ha/zapny-yardforce/blob/main/README.md">English</a> · Slovensky · <a href="https://zapny.eu">zapny.eu</a>
</p>

<p align="center">
  <a href="https://hacs.xyz"><img src="https://img.shields.io/badge/HACS-Custom-orange.svg" alt="HACS Custom"></a>
  <img src="https://img.shields.io/github/v/release/zapny-ha/zapny-yardforce" alt="Release">
</p>

---

**Zapny Yardforce** pripája do Home Assistantu robotické kosačky Yard Force, ktoré používajú
aplikáciu MOWAP. Spojí sa s nimi cez cloud MOWAP alebo priamo cez WiFi. Je súčasťou rodiny
[Zapny](https://zapny.eu): malé, spoľahlivé doplnky pre Home Assistant.

> [!WARNING]
> Skorá verzia. Skúšanie na skutočnej kosačke sa len začalo. Skutočná X50i bola pridaná cez
> cloud. Príkazy a rozvrh na nej zatiaľ nie sú potvrdené. Protokol pochádza zo statickej
> analýzy aplikácie MOWAP 1.5.2.

Ide o neoficiálnu integráciu. Nie je spojená s firmou Yard Force ani s aplikáciou MOWAP.

## Modely

| Model | Ovládanie cez túto integráciu |
| --- | --- |
| X50i | Pridaná a čítaná na skutočnej kosačke |
| X60i, X80i, X100i | Neskúšané. Majú spoločný návod s X50i. |
| AMIRO 350i, AMIRO 400i | Neskúšané. Aj ich návod uvádza aplikáciu MOWAP. |

Model vyberieš pri pridávaní kosačky. Ak cloud uvedie model z tohto zoznamu, je už
predvyplnený. Neskôr ho zmeníš v možnostiach integrácie. Podľa modelu sa kosačka pomenuje a
karta [Zapny Yardforce Mower Card][card] ju nakreslí. Na príkazy nemá vplyv. Kosačky pridané pred
verziou 0.7.0 sú X50i.

## Pripojenie

| | Cez cloud MOWAP | Priamo |
| --- | --- | --- |
| Funguje, keď | je kosačka na domácej WiFi a v aplikácii funguje aj cez mobilné dáta | Home Assistant dosiahne kosačku na TCP porte 8088 |
| Potrebuje | účet MOWAP s e-mailom alebo telefónnym číslom a heslom | adresu kosačky |

MOWAP používa priame spojenie iba na vlastnom hotspote kosačky, na adrese `11.11.11.254`.
Pri prvej skúške v domácej sieti bol port 8088 zatvorený, preto začni cloudom.

O cloude:

- **Použi heslo, ktoré nemáš nikde inde.** Cloud výrobcu neponúka šifrovanie. Aplikácia
  posiela meno a MD5 odtlačok hesla nechránene a táto integrácia tiež. Home Assistant ukladá
  odtlačok, nie heslo.
- Prihlásenie môže odhlásiť aplikáciu MOWAP v telefóne. Integrácia sa prihlasuje len vtedy,
  keď pridávaš kosačku alebo meníš účet.
- Ak chceš používať aplikáciu aj Home Assistant, vytvor druhý účet MOWAP, zdieľaj s ním
  kosačku (**Share device** v aplikácii, potom naskenuj kód druhým účtom) a ten použi v Home
  Assistante.
- Účty s prihlásením cez Google, Facebook alebo Twitter nie sú podporované. Aj pre ne použi
  druhý účet.

Priame spojenie overíš z počítača s Pythonom 3.13 a kópiou tohto repozitára. Skript iba číta
hodnoty a vypíše celú komunikáciu:

```sh
python tools/probe.py 192.168.1.50  # adresa kosačky v domácej sieti
python tools/probe.py               # pripojenie na hotspot kosačky
```

## Inštalácia cez HACS

1. HACS → ⋮ → **Vlastné repozitáre** → vlož `https://github.com/zapny-ha/zapny-yardforce` →
   typ **Integrácia**.
2. Nainštaluj **Zapny Yardforce** a reštartuj Home Assistant.
3. **Nastavenia → Zariadenia a služby → Pridať integráciu → Zapny Yardforce**, vyber spojenie a
   potom model.

**Aktualizácia z verzie 0.8.0 alebo staršej:** integrácia má od verzie 0.9.0 nové vnútorné
meno `zapny_yardforce`. Home Assistant ju berie ako novú, preto treba kosačku pridať znova a
znova nastaviť rozvrh.

1. Zapíš si časy rozvrhu a možnosti integrácie.
2. V **Nastavenia → Zariadenia a služby** odstráň starý záznam kosačky.
3. Aktualizuj integráciu v HACS a reštartuj Home Assistant.
4. Pridaj **Zapny Yardforce** znova podľa kroku 3 vyššie, potom nastav možnosti a rozvrh.
5. Skontroluj ID entít v kartách a automatizáciách. Ak používaš kartu rozvrhu, zmeň jej `type`
   na `custom:zapny-yardforce-schedule-card`.
6. Ak priečinok `custom_components/yardforce_x50i` ostal, zmaž ho.

Vyžaduje Home Assistant 2026.2 alebo novší. Ikona integrácie sa zobrazuje od verzie 2026.3.

## Entity

| Entita | Obsah |
| --- | --- |
| Kosačka | Činnosť, štart, pauza a návrat do stanice. Funguje s bežnými kartami a akciami pre kosačky. |
| Batéria | Nabitie v percentách |
| Nabíja sa | Či sa kosačka nabíja |
| Stav | Podrobný stav, napríklad zdvihnutá, uviaznutá alebo mimo času kosenia |
| Rozvrh kosenia | Prepínač rozvrhu v Home Assistante, použiteľný aj v automatizácii podľa počasia |
| Vynechať najbližšie kosenie | Prepínač, ktorý vynechá najbližší plánovaný štart a potom sa sám vypne |
| Dážď | Sucho, prší alebo tráva schne, aj s časom, kedy uschne. Existuje, keď je vybraný dažďový senzor alebo počasie. |
| Najbližšie plánované kosenie | Kedy rozvrh kosačku najbližšie spustí |
| Ultrazvukový senzor, Vzdialenosť ultrazvukového senzora | Nastavenia uložené v kosačke |
| Kosenie po krajoch | Nastavenie uložené v kosačke (v aplikácii *Trimming*) |
| Šírka okraja | Nastavenie uložené v kosačke (v aplikácii *Width* v časti *Boundary set*) |
| Signál obvodového kábla | V aplikácii *Signal*, S1 alebo S2. Musí sedieť s nabíjacou stanicou, inak kosačka nemusí kábel rozpoznať. |
| Dažďový senzor, Oneskorenie po daždi | Nastavenia uložené v kosačke |
| Synchronizovať čas | Nastaví dátum a čas kosačky podľa Home Assistantu |
| Posledná porucha | Posledná porucha, ktorú kosačka ohlásila. Ostáva aj po jej odstránení. |

Nastavenia ukazujú, čo hlási kosačka, a znova sa čítajú každých 10 minút. Nastavenie, na
ktoré kosačka neodpovie, entitu nedostane.

## Rozvrh kosenia

Správcovia nájdu v bočnom paneli položku **Kosenie**. Tam nastavíš časy pre každý deň a
rozvrh zapneš. Po inštalácii je vypnutý.

<img src="docs/screenshots/panel.png" alt="Panel rozvrhu vo svetlej a tmavej téme" width="700">

- Rovnaký rozvrh je aj karta na dashboard. V úprave dashboardu zvoľ **Pridať kartu** a
  vyhľadaj **Zapny Yardforce Schedule Card**. Časy môžu meniť iba správcovia, ostatní ich vidia.
- Home Assistant kosačku na začiatku každého času spustí a na konci pošle späť. Kosenia,
  ktoré spustíš mimo týchto časov, nechá tak.
- Panel aj karta ukážu, či najbližší štart prebehne načas alebo čo ho zdržiava, a prečo sa
  posledný neuskutočnil. **Vynechať** zruší iba tento jeden štart a dovtedy sa dá vrátiť. Ak
  kosenie čaká, napríklad na suchú trávu, vynechá sa práve to.
- Ak má rozvrh čakať na suchú trávu, otvor možnosti integrácie (ozubené koliesko v časti
  **Nastavenia → Zariadenia a služby → Zapny Yardforce**) a vyber dažďový senzor, entitu počasia
  alebo oboje a čas schnutia. Keď je mokro, štart počká a plánované kosenie sa pošle späť.
  Začne alebo pokračuje, ak uschne aspoň 15 minút pred koncom plánovaného času. Ručný štart
  v Home Assistante funguje za každého počasia. Nedostupná entita sa berie ako sucho. Panel
  aj karta ukazujú hodnoty vybraných entít aj pri vypnutom rozvrhu.
- Štart sa vynechá, keď kosačka hlási problém alebo sa nedá spustiť do 5 minút. Nevyrazí
  teda, keď ju niekto zapne neskôr.
- Kým Home Assistant nebeží, nič sa nespustí a zmeškaný štart sa nenahrádza. Návrat sa
  dobehne, najviac do hodiny.
- Kosačka môže mať uložený vlastný rozvrh a spustiť sa v inom čase. Panel ho ukáže. Aby sa to
  nestalo, vypni v aplikácii MOWAP všetky dni kosenia.

Na skutočnej kosačke treba ešte potvrdiť dve veci: že sa na príkaz spustí aj s vypnutým
vlastným rozvrhom a či po nabití v plánovanom čase pokračuje v kosení.

Prepínače a pásiky majú jantárovú farbu Zapny. Zmeníš ju v téme cez `zapny-theme-accent`,
napríklad `zapny-theme-accent: "#4caf50"`.

## Bezpečnosť

Štart kosačky roztočí nože. Automatizácie chráň podmienkami a prvýkrát ju spúšťaj, keď na ňu
vidíš.

Integrácia nikdy neposiela obnovenie továrenských nastavení ani aktualizáciu firmvéru.

## Riešenie problémov

Na stránke integrácie zapni ladiace záznamy, zapíše sa celá komunikácia s kosačkou. Záznam
obsahuje MAC adresu kosačky, ale nie heslo ani jeho odtlačok.

### Prečo zatiaľ nefunguje lokálne ovládanie (beta)

Kosačku pripojenú cez cloud možno skúšať aj v domácej sieti, aby sa zistilo, prečo tam priame
ovládanie nefunguje. V možnostiach integrácie vyplň pole **Adresa kosačky v domácej sieti**.
Prázdne pole znamená vypnuté.

- Home Assistant potom každých 5 minút a po každej zmene, ktorú ohlási cloud, vyskúša porty
  8088 a 5000. Počúva, opýta sa na stav a zapíše všetko, čo zachytí. Nikdy neposiela príkaz,
  ktorý by kosačkou pohol alebo zmenil jej nastavenie.
- Entity ďalej používajú iba cloud. Neúspešný pokus ich neovplyvní.
- Záznam získaš cez **Nastavenia → Zariadenia a služby → Zapny Yardforce**, ⋮ pri kosačke a
  **Stiahnuť diagnostiku**. Rovnaký text je v konfiguračnom priečinku v súbore
  `zapny_yardforce_local_<MAC>.log`. Obsahuje IP a MAC adresu kosačky, ale nič o účte. Má
  najviac asi 1 MB a zmaže sa spolu s kosačkou.

## Podpora

- Chyby a nápady: [Issues](https://github.com/zapny-ha/zapny-yardforce/issues)
- Pri hlásení uveď verziu Home Assistantu, verziu integrácie a záznam
  (**Nastavenia → Systém → Záznamy**).
- Dokumentácia a novinky: [zapny.eu](https://zapny.eu)

## Vývoj a pôvod

Informácie pre vývojárov a pôvod prevzatých častí sú v [anglickom README](README.md#development).

## Licencia

[MIT](LICENSE)

---

<sub>Zapny je nezávislý projekt, nie je spojený s Home Assistant, Nabu Casa, Yard Force ani MOWAP.</sub>

[card]: https://github.com/zapny-ha/zapny-yardforce-mower-card
