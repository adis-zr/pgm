import hashlib as h,tarfile as t,json,pathlib as p
root=p.Path('refs')
m=json.load(open(root/'PGM_FM38_MANIFEST.json'))
assert h.sha256((root/m['archive']['name']).read_bytes()).hexdigest()=='0d132db5987f80def00c2167d43579112f145e9f030444acc867ae7ef8bc9059'
assert h.sha256((root/'PGM_FM38_MANIFEST.json').read_bytes()).hexdigest()=='d34d9ff10f1eb3f250007dcbee6cf5ed87d512620e8d0fc64e8e589f7c1dbfb6'
expected={z['path']:z for z in m['members']}
assert len(expected)==len(m['members'])==708
with t.open(root/m['archive']['name']) as f:
 for item in f:
  assert item.isfile()
  b=f.extractfile(item).read();e=expected.pop(item.name)
  assert len(b)==e['bytes'] and h.sha256(b).hexdigest()==e['sha256']
  q=p.Path(item.name);assert q.parts[0]=='fm38' and '..' not in q.parts
  (root/q.parent).mkdir(parents=True,exist_ok=True);(root/q).write_bytes(b)
assert not expected
print('verified all 708 members')
