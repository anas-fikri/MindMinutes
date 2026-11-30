import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import "../../src/i18n";
import { LoginScreen } from "../../src/screens/Screens";

describe("LoginScreen", () => {
  it("produksi (SSO saja): tombol SSO, tanpa kolom token, pesan galat dari engine", () => {
    render(<LoginScreen config={{ oidc: true, userTokens: false }} loginError="not_registered" tokenError={false} onToken={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Masuk dengan SSO perusahaan" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Token pengguna")).toBeNull();
    expect(screen.getByRole("alert")).toHaveTextContent("belum terdaftar");
  });

  it("kode galat tak dikenal memakai pesan umum (tidak menampilkan teks mentah)", () => {
    render(<LoginScreen config={{ oidc: true, userTokens: false }} loginError="sesuatu_baru" tokenError={false} onToken={vi.fn()} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Gagal masuk");
  });

  it("dev tanpa IdP: hanya formulir token", () => {
    render(<LoginScreen config={{ oidc: false, userTokens: true }} loginError={null} tokenError={false} onToken={vi.fn()} />);
    expect(screen.queryByRole("button", { name: "Masuk dengan SSO perusahaan" })).toBeNull();
    expect(screen.getByLabelText("Token pengguna")).toBeInTheDocument();
  });
});
