"""Compile the actual input loop with simulated keys, without booting GRUB.

Run with: python3 tests/test_passphrase.py
"""

from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "module/unlock_theme.c").read_text()
start = source.index("static int\nread_passphrase (")
end = source.index("\n/* The real cryptomount", start)

harness = r"""
#include <assert.h>
#include <ctype.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

typedef size_t grub_size_t;
#define GRUB_TERM_ESC 27
#define grub_memset memset
#define grub_isprint isprint

struct screen {
  grub_size_t pass_len;
  int cursor_on;
  int state;
  unsigned long attempt;
};
static const char *keys;
static size_t key_index;
static void draw_screen (struct screen *s) { (void) s; }
static int read_key (struct screen *s) {
  (void) s;
  /* Fail instead of hanging if the loop unexpectedly needs more input. */
  assert (keys[key_index] != '\0');
  return (unsigned char) keys[key_index++];
}
""" + source[start:end] + r"""

static void check (const char *input, const char *expected, int accepted,
                   int state) {
  struct screen s = {0, 0, state, 2};
  char buf[8] = {0};
  keys = input;
  key_index = 0;
  assert (read_passphrase (&s, buf, sizeof (buf)) == accepted);
  assert (key_index == strlen (input));
  assert (strcmp (buf, expected) == 0);
  assert (s.pass_len == strlen (expected));
  assert (s.attempt == 2);
  assert (s.state == state);
}

int main (void) {
  check ("\n\r\n\rtest\n", "test", 1, 1);
  check ("\n\rtest\r", "test", 1, 1);
  check ("\n\n\n\ntest\n", "test", 1, 4); /* After wrong password. */
  check ("x\b\n\rtest\n", "test", 1, 1);
  check ("secret\033\n\rtest\n", "test", 1, 1);
  check ("\n\r\033", "", 0, 1);
  check ("secret\033\033", "", 0, 1);
  check ("test\n", "test", 1, 1);
  check ("123456789\n", "1234567", 1, 1);
  puts ("PASS: 9 passphrase input cases");
  return 0;
}
"""

with tempfile.TemporaryDirectory(prefix="unlock-input-test-") as tmp:
    c_file = Path(tmp) / "test.c"
    binary = Path(tmp) / "test"
    c_file.write_text(harness)
    subprocess.run(
        ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", str(c_file), "-o", str(binary)],
        check=True,
    )
    subprocess.run([str(binary)], check=True)
