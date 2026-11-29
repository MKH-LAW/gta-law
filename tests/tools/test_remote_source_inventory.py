import json
from pathlib import Path
import tempfile
import unittest
import unicodedata
import build_court_graph_registry as graph


class RemoteOriginalTests(unittest.TestCase):
    def test_remote_pdf_is_not_replaced_by_local_markdown(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'raw').mkdir()
            (root / 'raw/example.md').write_text('Extracted text')
            original = 'raw/court-documents/районный.pdf'
            (root / '.gta-runtime').mkdir()
            inventory = root / '.gta-runtime/source-inventory.json'
            inventory.write_text(json.dumps({'files':[{'path':unicodedata.normalize('NFD', original)}]}))
            index = graph.build_basename_index(root)
            self.assertTrue(graph.existing_workspace_file(root, original))
            self.assertEqual(graph.repair_source_path(root, original, index), original)
            self.assertIn(original, index['районный.pdf'])


if __name__ == '__main__':
    unittest.main()
