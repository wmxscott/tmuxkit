# Draft formula for wmxscott/homebrew-tap. Fill in sha256 once v1.0.2 is tagged:
#   curl -sL https://github.com/wmxscott/tmuxkit/archive/refs/tags/v1.0.2.tar.gz | shasum -a 256
class Tmuxkit < Formula
  include Language::Python::Virtualenv

  desc "Opinionated tmux setup for git worktrees and coding agents"
  homepage "https://github.com/wmxscott/tmuxkit"
  url "https://github.com/wmxscott/tmuxkit/archive/refs/tags/v1.0.2.tar.gz"
  sha256 "0000000000000000000000000000000000000000000000000000000000000000"
  license "MIT"
  head "https://github.com/wmxscott/tmuxkit.git", branch: "main"

  depends_on "fzf"
  depends_on "python@3.14"
  depends_on "tmux"
  depends_on "wmxscott/tap/hotbar"
  depends_on "wmxscott/tap/switchboard"
  depends_on "wmxscott/tap/wkt"

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "tmuxkit #{version}", shell_output("#{bin}/tmuxkit --version")
  end
end
