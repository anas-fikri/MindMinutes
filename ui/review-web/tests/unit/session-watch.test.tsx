import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import "../../src/i18n";
import { ApiError, type ReviewClient, type SessionStatus } from "../../src/api";
import { SessionWatch } from "../../src/components/SessionWatch";

const MIN = 60_000;
const T0 = Date.UTC(2026, 11, 2, 9, 0);

/** Klien tiruan: sesi idle 60 menit, absolut `absMin` menit sejak T0. `skewMs` = jam klien lebih cepat dari jam server. */
function fakeClient(absMin = 600, skewMs = 0) {
  const server = () => Date.now() - skewMs;
  let lastSeen = T0 - skewMs;
  const abs = T0 - skewMs + absMin * MIN;
  const status = (): SessionStatus => {
    const idle = lastSeen + 60 * MIN;
    return { idleExpiresAt: new Date(idle).toISOString(), absoluteExpiresAt: new Date(abs).toISOString(), idleMinutes: 60,
      idleRemainingS: Math.max(0, Math.floor((idle - server()) / 1000)), absoluteRemainingS: Math.max(0, Math.floor((abs - server()) / 1000)) };
  };
  const alive = () => server() < Math.min(lastSeen + 60 * MIN, abs);
  return {
    touch: () => { lastSeen = server(); },
    sessionStatus: vi.fn(async () => { if (!alive()) throw new ApiError(401, "x", "session_expired"); return status(); }),
    extendSession: vi.fn(async () => { lastSeen = server(); return status(); }),
    me: vi.fn(async (): Promise<unknown> => { throw new ApiError(401, "x"); }),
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
    expect(document.querySelector(".session-timer")?.textContent).toMatch(/^[45]:\d\d$/);
    expect(screen.getByRole("dialog").textContent).toContain("sekitar 5 menit");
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

  it("jam klien 10 menit lebih cepat: peringatan tetap 5 menit sebelum habis menurut server", async () => {
    const c = fakeClient(600, 10 * MIN);
    render(<SessionWatch client={asClient(c)} onExpired={vi.fn()} onLogout={vi.fn()} />);
    await advance(54 * MIN);
    expect(screen.queryByRole("dialog")).toBeNull();
    await advance(1 * MIN + 1000);
    expect(screen.getByRole("dialog")).toBeTruthy();
  });

  it("galat jaringan: tetap mengawasi dan mencoba lagi", async () => {
    const c = fakeClient();
    c.sessionStatus.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    render(<SessionWatch client={asClient(c)} onExpired={vi.fn()} onLogout={vi.fn()} />);
    await advance(31_000);
    expect(c.sessionStatus).toHaveBeenCalledTimes(2);
    await advance(55 * MIN);
    expect(screen.getByRole("dialog")).toBeTruthy();
  });

  it("cookie basi tapi masih masuk lewat token PoC: tidak dianggap habis", async () => {
    const c = fakeClient(0); // cookie sudah tidak berlaku sejak awal
    c.me.mockResolvedValue({ personId: "u-rina", displayName: "Rina" });
    const onExpired = vi.fn();
    render(<SessionWatch client={asClient(c)} onExpired={onExpired} onLogout={vi.fn()} />);
    await advance(2 * MIN);
    expect(onExpired).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).toBeNull();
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
