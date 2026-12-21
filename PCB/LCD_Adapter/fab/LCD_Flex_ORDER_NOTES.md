# LCD flex: JLCPCB Flex order settings and notes (TCAN-59)

Upload `LCD_Flex_gerbers.zip`. JLC does not parse stiffener options from Gerbers for non-EasyEDA files: set them by hand
in the order form and paste the notes below into the order remarks (JLC capabilities page, read 2026-12-19 [doc]).

| Setting | Value |
|---|---|
| Layers | 1 layer, 25 um PI base |
| Finished thickness | **0.07 mm** (this is the 0.5 oz copper stack: PI 0.025 + Cu 0.018 + coverlay 0.0275) |
| Copper | **0.5 oz (18 um)**. Not 1 oz: 1 oz is the 0.11 mm stack |
| Surface finish | ENIG |
| Coverlay | yellow |
| Stiffener | **PI, 0.25 mm**, one piece, on the **BACK** (side opposite the copper) of the J1 end |
| Qty | 5 |

Order remarks (paste):

> Single-layer flex 20.5 x 80 mm. Stiffener: PI 0.25 mm, on the BACK side (opposite the copper), one piece, shape = the
> filled polygon on layer User.1 in the Gerber LCD_Flex-User_1.gbr (x 0-20.5, y 74-80 mm, flush with the J1 end edge).
> Gold-finger area at that end (40 fingers 0.35 x 3.0 mm, no coverlay) must be 0.30 +-0.03 mm total (connector spec);
> with 0.07 mm FPC + 0.25 mm PI I calculate 0.2925 mm. Please confirm in the preview, and tell me before production
> if you see a problem. The coverlay opening over the fingers may be one window (finger gaps are 0.15 mm): that is fine.
> The other end (U33 end, fingers 0.30 x 3.0 mm) has no stiffener.

Why 0.07 + 0.25 (calculation in `docs/design-notes.md` section 11): JLC's gold-finger calculator subtracts one coverlay
layer from the FPC thickness because fingers have no coverlay [doc]. Finger area = 0.07 - 0.0275 = 0.0425 mm, plus 0.25 = 0.2925.
JLC's finger-area tolerance is +-0.03 (stiffener tolerance and adhesive not stated [unverified]).
