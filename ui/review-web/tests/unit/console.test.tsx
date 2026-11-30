import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import "../../src/i18n";
import { DEMO_CODE, MockReviewClient } from "../../src/api/mock";
import { DestructiveConfirm, slaInfo } from "../../src/components/console";
import { AuthScreen } from "../../src/screens/AuthScreen";

const H = 3600_000;

describe("slaInfo (tenggat 3×24 jam)", () => {
  const now = Date.UTC(2026, 10, 30, 10);
  it("terlambat / ≤24 jam / aman / selesai", () => {
    expect(slaInfo(new Date(now - 5 * H).toISOString(), "open", null, now)).toMatchObject({ state: "overdue", hours: 5 });
    expect(slaInfo(new Date(now + 18 * H).toISOString(), "in_progress", null, now)).toMatchObject({ state: "soon", hours: 18 });
    expect(slaInfo(new Date(now + 24 * H).toISOString(), "open", null, now).state).toBe("soon");
    expect(slaInfo(new Date(now + 61 * H).toISOString(), "open", null, now)).toMatchObject({ state: "ok", hours: 61 });
    expect(slaInfo(new Date(now - 99 * H).toISOString(), "done", "2026-11-29T00:00:00Z", now).state).toBe("done");
  });
});

describe("DestructiveConfirm", () => {
  it("tombol aktif hanya setelah mengetik HAPUS (tidak peka huruf/spasi)", () => {
    const onConfirm = vi.fn();
    render(<DestructiveConfirm open title="Hapus?" description="Permanen." confirmLabel="Hapus permanen" onConfirm={onConfirm} onCancel={vi.fn()} />);
    const btn = screen.getByRole("button", { name: "Hapus permanen" });
    const input = screen.getByLabelText("Ketik HAPUS untuk melanjutkan");
    fireEvent.change(input, { target: { value: "HAPU" } });
    expect(btn).toBeDisabled();
    fireEvent.change(input, { target: { value: " h a p u s " } });
    expect(btn).toBeEnabled();
    fireEvent.click(btn);
    expect(onConfirm).toHaveBeenCalledOnce();
  });
});

describe("AuthScreen (mock)", () => {
  const cfg = { oidc: false, userTokens: false, password: true, registration: "open" as const, domains: ["mindminutes.example"] };

  it("daftar: domain di luar daftar ditolak sebelum kode dikirim", async () => {
    render(<AuthScreen client={new MockReviewClient(0)} config={cfg} loginError={null} tokenError={false} onAuthed={vi.fn()} onToken={vi.fn()} />);
    fireEvent.click(screen.getByRole("tab", { name: "Daftar" }));
    expect(screen.getByText("Gunakan email @mindminutes.example")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Email kantor"), { target: { value: "orang@gmail.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Kirim kode" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Gunakan email kantor @mindminutes.example");
  });

  it("daftar 2 langkah dengan kode → masuk", async () => {
    const onAuthed = vi.fn();
    render(<AuthScreen client={new MockReviewClient(0)} config={cfg} loginError={null} tokenError={false} onAuthed={onAuthed} onToken={vi.fn()} />);
    fireEvent.click(screen.getByRole("tab", { name: "Daftar" }));
    fireEvent.change(screen.getByLabelText("Email kantor"), { target: { value: "nina@mindminutes.example" } });
    fireEvent.click(screen.getByRole("button", { name: "Kirim kode" }));
    expect(await screen.findByRole("heading", { name: "Masukkan kode dari email" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Kode dari email"), { target: { value: DEMO_CODE } });
    fireEvent.change(screen.getByLabelText("Nama lengkap"), { target: { value: "Nina Lestari" } });
    fireEvent.change(screen.getByLabelText("Kata sandi"), { target: { value: "pendek" } });
    fireEvent.click(screen.getByRole("button", { name: "Buat akun" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("minimal 10 karakter");
    fireEvent.change(screen.getByLabelText("Kata sandi"), { target: { value: "kopi-susu-gula-aren" } });
    fireEvent.click(screen.getByRole("button", { name: "Buat akun" }));
    await waitFor(() => expect(onAuthed).toHaveBeenCalledOnce());
  });

  it("masuk gagal: satu pesan umum; pendaftaran ditutup menyembunyikan tab Daftar", async () => {
    render(<AuthScreen client={new MockReviewClient(0)} config={{ ...cfg, registration: "off" }} loginError={null} tokenError={false} onAuthed={vi.fn()} onToken={vi.fn()} />);
    expect(screen.queryByRole("tab", { name: "Daftar" })).toBeNull();
    fireEvent.change(screen.getByLabelText("Email kantor"), { target: { value: "rina@mindminutes.example" } });
    fireEvent.change(screen.getByLabelText("Kata sandi"), { target: { value: "salah-salah-salah" } });
    fireEvent.click(screen.getByRole("button", { name: "Masuk" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Email atau kata sandi salah.");
  });

  it("galat dari SSO (?login_error) ditampilkan dengan teks aman; token dev tidak muncul di produksi", () => {
    render(<AuthScreen client={new MockReviewClient(0)} config={{ ...cfg, oidc: true }} loginError="not_registered" tokenError={false} onAuthed={vi.fn()} onToken={vi.fn()} />);
    expect(screen.getByRole("alert")).toHaveTextContent("belum terdaftar");
    expect(screen.getByRole("button", { name: "Masuk dengan SSO perusahaan" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Token pengguna")).toBeNull();
  });
});
