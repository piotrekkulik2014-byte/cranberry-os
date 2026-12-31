/* Cranberry Start: program startowy Cranberry OS (UEFI).
   Od razu rysuje logo, wczytuje jądro Linuksa i oddaje mu ekran. Nie ma czekania ani menu.
   Zabezpieczenie: liczy nieudane starty w pliku \cranberry\proby. Po dwóch z rzędu albo po
   wciśnięciu dowolnego klawisza uruchamia zapasowy program (GRUB). Licznik zeruje działający system. */
#include <efi.h>
#include <efilib.h>
#include "logo.h" /* LOGO_W, LOGO_H, logo_kolory[], logo_dane[] (długość, kolor) */

#define TLO 0x0017131a
static EFI_HANDLE Ja; static EFI_LOADED_IMAGE *Obraz; static EFI_FILE_HANDLE Dysk;

static EFI_FILE_HANDLE otworz(CHAR16 *n, UINT64 tryb) {
  EFI_FILE_HANDLE f = NULL; return EFI_ERROR(uefi_call_wrapper(Dysk->Open, 5, Dysk, &f, n, tryb, 0)) ? NULL : f;
}
static UINTN czytaj(CHAR16 *n, void *b, UINTN ile) {
  EFI_FILE_HANDLE f = otworz(n, EFI_FILE_MODE_READ); if (!f) return 0;
  if (EFI_ERROR(uefi_call_wrapper(f->Read, 3, f, &ile, b))) ile = 0;
  uefi_call_wrapper(f->Close, 1, f); return ile;
}
static void logo(void) {
  EFI_GRAPHICS_OUTPUT_PROTOCOL *g; EFI_GUID id = EFI_GRAPHICS_OUTPUT_PROTOCOL_GUID;
  if (EFI_ERROR(uefi_call_wrapper(BS->LocateProtocol, 3, &id, NULL, (void **)&g))) return;
  UINTN w = g->Mode->Info->HorizontalResolution, h = g->Mode->Info->VerticalResolution; UINT32 tlo = TLO, *b;
  uefi_call_wrapper(g->Blt, 10, g, (void *)&tlo, EfiBltVideoFill, 0, 0, 0, 0, w, h, 0);
  if (w < LOGO_W || h < LOGO_H || !(b = AllocatePool(LOGO_W * LOGO_H * 4))) return;
  UINTN i = 0, k = 0; for (; k + 1 < sizeof(logo_dane) && i < LOGO_W * LOGO_H; k += 2) for (UINTN n = logo_dane[k]; n && i < LOGO_W * LOGO_H; n--) b[i++] = logo_kolory[logo_dane[k + 1]];
  uefi_call_wrapper(g->Blt, 10, g, (void *)b, EfiBltBufferToVideo, 0, 0, (w - LOGO_W) / 2, (h - LOGO_H) / 2 - h / 20, LOGO_W, LOGO_H, 0);
  FreePool(b);
}
static EFI_STATUS uruchom(CHAR16 *plik, CHAR16 *opcje) {
  EFI_HANDLE h; EFI_LOADED_IMAGE *o; EFI_STATUS s; EFI_DEVICE_PATH *d = FileDevicePath(Obraz->DeviceHandle, plik);
  s = uefi_call_wrapper(BS->LoadImage, 6, FALSE, Ja, d, NULL, 0, &h); if (EFI_ERROR(s)) return s;
  if (opcje) {
    s = uefi_call_wrapper(BS->HandleProtocol, 3, h, &LoadedImageProtocol, (void **)&o); if (EFI_ERROR(s)) return s;
    o->LoadOptions = opcje; o->LoadOptionsSize = (StrLen(opcje) + 1) * sizeof(CHAR16);
  }
  return uefi_call_wrapper(BS->StartImage, 3, h, NULL, NULL);
}
static BOOLEAN klawisz(void) {
  EFI_INPUT_KEY k; for (int i = 0; i < 6; i++) { if (!EFI_ERROR(uefi_call_wrapper(ST->ConIn->ReadKeyStroke, 2, ST->ConIn, &k))) return TRUE; uefi_call_wrapper(BS->Stall, 1, 25000); }
  return FALSE;
}
EFI_STATUS EFIAPI efi_main(EFI_HANDLE ja, EFI_SYSTEM_TABLE *st) {
  static CHAR8 tekst[2000]; static CHAR16 opcje[2001]; CHAR8 proby = 0; EFI_FILE_HANDLE f;
  InitializeLib(ja, st); Ja = ja; logo();
  if (EFI_ERROR(uefi_call_wrapper(BS->HandleProtocol, 3, ja, &LoadedImageProtocol, (void **)&Obraz)) || !(Dysk = LibOpenRoot(Obraz->DeviceHandle))) return EFI_LOAD_ERROR;
  czytaj(L"\\cranberry\\proby", &proby, 1); if (proby < '0' || proby > '9') proby = '0';
  UINTN ile = czytaj(L"\\cranberry\\opcje.txt", tekst, sizeof(tekst));
  if (ile && proby < '2' && !klawisz() && (f = otworz(L"\\cranberry\\proby", EFI_FILE_MODE_READ | EFI_FILE_MODE_WRITE))) {
    UINTN j = 1; proby++; EFI_STATUS s = uefi_call_wrapper(f->Write, 3, f, &j, &proby); uefi_call_wrapper(f->Close, 1, f);
    if (!EFI_ERROR(s)) {  /* bez działającego licznika lepiej od razu pójść zapasową drogą */
      for (UINTN i = 0; i < ile && tekst[i] >= ' '; i++) opcje[i] = tekst[i];
      uruchom(L"\\cranberry\\linux.efi", opcje);
    }
  }
  uruchom(L"\\EFI\\ubuntu\\grubx64.efi", NULL); uruchom(L"\\EFI\\BOOT\\grubx64.efi", NULL);
  return EFI_LOAD_ERROR; /* płyta główna spróbuje następnego wpisu */
}
