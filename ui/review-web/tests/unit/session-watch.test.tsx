import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import "../../src/i18n";
import { ApiError, type ReviewClient, type SessionStatus } from "../../src/api";
import { SessionWatch } from "../../src/components/SessionWatch";

const MIN = 60_000;
const T0 = Date.UTC(2026, 11, 2, 9, 0);

/** Klien tiruan: sesi idle 60 menit, absolut `absMin` menit sejak T0. */
function fakeClient(absMin = 600) {
  let lastSeen = T0;
  const status = (): SessionStatus => ({ idleExpiresAt: new Date(lastSeen + 60 * MIN).toISOString(), absoluteExpiresAt: new Date(T0 + absMin * MIN).toISOString(), idleMinutes: 60 });
  const alive = () => Date.now() < Math.min(lastSeen + 60 * MIN, T0 + absMin * MIN);
  return {
    touch: () => { lastSeen = Date.now(); },
    sessionStatus: vi.fn(async () => { if (!alive()) throw new ApiError(401, "x", "session_expired"); return status(); }),
    extendSession: vi.fn(async () => { lastSeen = Date.now(); return status(); }),
  };
}
const asClient = (c: ReturnType<typeof fakeClient>) => c as unknown as ReviewClient;
const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

describe("SessionWatch", () => {
  beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(T0); });
  afterEach(() => { vi.useRealTimers(); });

  it("peringatan muncul 5 menit sebelum habis; 'Tetap masuk' memperpanjang", async () => {
    const c = fakeClient();
    render(<SessionWatch client={asClient(c)} onExpired={vi.fn()} onLogout={vi.fn()} />);
    await advance(54 * MIN);
    expect(screen.queryByRole("dialog")).toBeNull();
    await advance(1 * MIN + 1000);
    expect(screen.getByRole("dialog", { name: "Sesi akan berakhir" })).toBeTruthy();
    expect(screen.getByRole("timer").textContent).toMatch(/^[45]:\d\d$/);
    fireEvent.click(screen.getByRole("button", { name: "Tetap masuk" }));
    await advance(100);
    expect(c.extendSession).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("aktivitas lain (tab lain/simpan otomatis) memperpanjang: dicek ulang, tidak ada peringatan", async () => {
    const c = fakeClient();
    render(<SessionWatch client={asClient(c)} onExpired={vi.fn()} onLogout={vi.fn()} />);
    await advance(30 * MIN);
    c.touch(); // request lain di menit 30
    await advance(26 * MIN); // menit 56: tanpa cek ulang ini sudah jendela peringatan
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(c.sessionStatus).toHaveBeenCalledTimes(2);
  });

  it("waktu habis → onExpired", async () => {
    const c = fakeClient();
    const onExpired = vi.fn();
    render(<SessionWatch client={asClient(c)} onExpired={onExpired} onLogout={vi.fn()} />);
    await advance(56 * MIN); // peringatan tampil, hitung mundur berjalan
    expect(onExpired).not.toHaveBeenCalled();
    await advance(5 * MIN);
    expect(onExpired).toHaveBeenCalled();
  });

  it("batas absolut tidak bisa diperpanjang: tanpa tombol 'Tetap masuk'", async () => {
    const c = fakeClient(30);
    const onLogout = vi.fn();
    render(<SessionWatch client={asClient(c)} onExpired={vi.fn()} onLogout={onLogout} />);
    await advance(26 * MIN);
    expect(screen.getByRole("dialog").textContent).toContain("Batas lama sesi tercapai");
    expect(screen.queryByRole("button", { name: "Tetap masuk" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Keluar sekarang" }));
    expect(onLogout).toHaveBeenCalled();
  });

  it("mode token PoC (no_session): tidak mengawasi", async () => {
    const c = fakeClient();
    c.sessionStatus.mockRejectedValue(new ApiError(401, "x", "no_session"));
    const onExpired = vi.fn();
    render(<SessionWatch client={asClient(c)} onExpired={onExpired} onLogout={vi.fn()} />);
    await advance(120 * MIN);
    expect(onExpired).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
