/* Logo i pasek ładowania od włączenia systemu do pojawienia się ekranu drukarki. Rysuje prosto po /dev/fb0. */
#include <fcntl.h>
#include <linux/fb.h>
#include <linux/kd.h>
#include <signal.h>
#include <stdint.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include "logo.h"
#define TLO 0x17131a
static volatile sig_atomic_t koniec; static void stop(int s) { (void)s; koniec = 1; }
static struct fb_var_screeninfo v; static struct fb_fix_screeninfo x; static uint8_t *ram; static size_t rozmiar;

static void punkt(int a, int b, uint32_t k) {
  if (a < 0 || b < 0 || a >= (int)v.xres || b >= (int)v.yres) return;
  uint8_t *p = ram + (size_t)(b + v.yoffset) * x.line_length + (size_t)(a + v.xoffset) * (v.bits_per_pixel / 8);
  if (v.bits_per_pixel == 32) *(uint32_t *)p = k; else if (v.bits_per_pixel == 16) *(uint16_t *)p = (k >> 8 & 0xf800) | (k >> 5 & 0x7e0) | (k >> 3 & 0x1f);
}
static uint32_t probka(int a, int b) { /* czy sterownik nie wyczyścił ekranu */
  uint8_t *p = ram + (size_t)(b + v.yoffset) * x.line_length + (size_t)(a + v.xoffset) * (v.bits_per_pixel / 8);
  return v.bits_per_pixel == 32 ? *(uint32_t *)p & 0xffffff : *(uint16_t *)p;
}
static int przygotuj(void) {
  int f = open("/dev/fb0", O_RDWR | O_CLOEXEC); if (f < 0) return 0;
  int ok = !ioctl(f, FBIOGET_VSCREENINFO, &v) && !ioctl(f, FBIOGET_FSCREENINFO, &x) && (v.bits_per_pixel == 32 || v.bits_per_pixel == 16);
  if (ok) { rozmiar = x.smem_len; ram = mmap(0, rozmiar, PROT_READ | PROT_WRITE, MAP_SHARED, f, 0); ok = ram != MAP_FAILED; }
  close(f); return ok;
}
int main(void) {
  signal(SIGTERM, stop); signal(SIGINT, stop); ino_t znany = 0; int krok = 0; uint32_t znak = 0;
  int tty = open("/dev/tty0", O_RDWR | O_CLOEXEC); if (tty >= 0) ioctl(tty, KDSETMODE, KD_GRAPHICS); /* napisy systemu nie zamalują logo */
  while (!koniec) {
    struct stat s; /* sterownik karty podmienia fb0 w trakcie startu: wtedy rysujemy od nowa */
    if (stat("/dev/fb0", &s)) { usleep(20000); continue; }
    if (s.st_ino != znany) {
      if (ram) { munmap(ram, rozmiar); ram = 0; }
      if (!przygotuj()) { ram = 0; usleep(20000); continue; }
      znany = s.st_ino; krok = 0;
    }
    int x0 = ((int)v.xres - LOGO_W) / 2, y0 = ((int)v.yres - LOGO_H) / 2 - (int)v.yres / 20;
    if (!krok || (krok % 10 == 0 && probka(2, 2) != znak)) {
      for (int b = 0; b < (int)v.yres; b++) if (b < y0 || b >= y0 + LOGO_H) for (int a = 0; a < (int)v.xres; a++) punkt(a, b, TLO); else { for (int a = 0; a < x0; a++) punkt(a, b, TLO), punkt((int)v.xres - 1 - a, b, TLO); }
      int i = 0; for (size_t k = 0; k + 1 < sizeof(logo_dane); k += 2) for (int n = logo_dane[k]; n; n--, i++) punkt(x0 + i % LOGO_W, y0 + i / LOGO_W, logo_kolory[logo_dane[k + 1]]);
      znak = probka(2, 2);
    }
    int dl = 160, seg = 48, poz = krok * 5 % (dl + seg) - seg, x1 = ((int)v.xres - dl) / 2, y1 = y0 + LOGO_H + 34; /* cienki pasek z przesuwającym się odcinkiem */
    for (int b = 0; b < 3; b++) for (int a = 0; a < dl; a++) punkt(x1 + a, y1 + b, a >= poz && a < poz + seg ? 0xd8315b : 0x2f2536);
    krok++; usleep(40000);
  }
  if (tty >= 0 && access("/tmp/.X11-unix/X0", F_OK)) ioctl(tty, KDSETMODE, KD_TEXT); /* instalator potrzebuje zwykłej konsoli */
  return 0; /* zostawia obraz, aż zasłoni go ekran drukarki */
}
