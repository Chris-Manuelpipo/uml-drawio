"""System sequence diagrams show only the primary actor(s) and the system (Gabay, Roques).

Run from the repository root:
    python3 -m unittest discover -s tests -v
"""
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills' / 'uml-drawio' / 'scripts'))
from lint import lint_file  # noqa: E402
from seqdsl import sequence  # noqa: E402

MANAGER, SYSTEM = ('M', ':Manager', 'actor'), ('S', ':Système', 'obj')
KERNEL = ('K', ':Kernel', 'sys_actor')
WITH_KERNEL = [('m', 'M', 'S', 'demanderStock()'), ('act', 'S'),
               ('m', 'S', 'K', 'lireStock()'), ('r', 'K', 'S', 'stock'),
               ('r', 'S', 'M', 'Stock affiché'), ('deact', 'S')]
WITHOUT_KERNEL = [('m', 'M', 'S', 'demanderStock()'), ('act', 'S'),
                  ('self', 'S', 'lireStock()'), ('r', 'S', 'M', 'Stock affiché'), ('deact', 'S')]


def lint(diagram, file_name):
    """Problems lint.py reports for this diagram saved as file_name, in both profiles."""
    with tempfile.TemporaryDirectory() as tmp:
        f = pathlib.Path(tmp) / file_name
        f.write_text(diagram.to_xml(), encoding='utf-8')
        return lint_file(f, 'gi') + lint_file(f, 'standard')


def secondary(problems):
    return [p for p in problems if 'secondary actor' in p]


class KernelInSystemSequence(unittest.TestCase):
    """:Kernel is a secondary actor: it must never get into a system sequence diagram."""

    def test_seqdsl_refuses_kernel(self):
        with self.assertRaisesRegex(ValueError, r'secondary actor :Kernel'):
            sequence('ssd_stock', [MANAGER, SYSTEM, KERNEL], WITH_KERNEL, kind='system')

    def test_seqdsl_refuses_keyword_variant(self):
        with self.assertRaisesRegex(ValueError, r':Kernel'):
            sequence('ssd_stock', [MANAGER, SYSTEM, ('K', ':Kernel', 'sys_actor_kw')], WITH_KERNEL,
                     kind='system')

    def test_seqdsl_detects_system_sequence_without_kind(self):
        for name in ('ssd_stock', '04a_ssd_stock', 'stock'):     # name, or the :Système lifeline
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, r':Kernel'):
                sequence(name, [MANAGER, SYSTEM, KERNEL], WITH_KERNEL)

    def test_lint_flags_kernel_in_system_sequence(self):
        # as if drawn by hand: kind='technical' skips the DSL check, lint.py must catch it
        d = sequence('ssd_stock', [MANAGER, SYSTEM, KERNEL], WITH_KERNEL, kind='technical')
        found = secondary(lint(d, 'ssd_stock.drawio'))
        self.assertEqual(len(found), 2, found)                   # one error per profile
        self.assertTrue(all('":Kernel"' in p for p in found), found)


class AllowedSequences(unittest.TestCase):

    def test_primary_actor_and_system_only(self):
        d = sequence('ssd_stock', [MANAGER, SYSTEM], WITHOUT_KERNEL, kind='system')
        self.assertEqual(secondary(lint(d, 'ssd_stock.drawio')), [])

    def test_system_actor_as_primary_actor(self):
        # a gateway that starts the use case, placed before the system: it is the primary actor
        gateway = ('G', ':Passerelle', 'sys_actor')
        d = sequence('ssd_mesures', [gateway, SYSTEM], [('m', 'G', 'S', 'transmettreMesure(m)')],
                     kind='system')
        self.assertEqual(secondary(lint(d, 'ssd_mesures.drawio')), [])

    def test_technical_sequence_stays_free(self):
        lifelines = [MANAGER, ('C', ':StockController', 'obj'), KERNEL]
        script = [('m', 'M', 'C', 'demanderStock()'), ('act', 'C'),
                  ('m', 'C', 'K', 'lireStock()'), ('r', 'K', 'C', 'stock'),
                  ('r', 'C', 'M', 'Stock affiché'), ('deact', 'C')]
        d = sequence('seq_stock', lifelines, script, kind='technical')
        self.assertEqual(secondary(lint(d, 'seq_stock.drawio')), [])


if __name__ == '__main__':
    unittest.main()
