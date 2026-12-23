/* The dash screen: one of screen_480x272.c or screen_1280x480.c, picked by the build. */
#ifndef SCREEN_H
#define SCREEN_H

#include "dash_shared.h"

void screen_build(void);
/* Draws one good snapshot. It also clears a screen_alert(), unless the data itself raises one. */
void screen_show(const dash_snapshot_t *s, uint32_t now_ms);
/* Full-screen alert, NULL to clear. */
void screen_alert(const char *text);
bool screen_alert_on(void);

#endif /* SCREEN_H */
