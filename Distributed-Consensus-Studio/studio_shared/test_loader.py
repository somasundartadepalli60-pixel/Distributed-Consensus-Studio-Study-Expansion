"""Register the compact data-driven test inventory without emitting repeated source."""
import ast
import copy
import json
from pathlib import Path

def read_cases(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    for group,rows in data.items():
        if not group.startswith('case_') or not isinstance(rows,list):
            raise ValueError('Invalid test case manifest')
        for row in rows:
            if not isinstance(row.get('source'),str) or not isinstance(row.get('values'),list):
                raise ValueError('Invalid test case record')
    return data

def register_cases(test_class, functions, path):
    def bind(test, values, source):
        def method(self):
            return test(self,copy.deepcopy(values))
        method.__doc__ = source
        return method
    for group,rows in read_cases(path).items():
        test=functions[group]
        for index,row in enumerate(rows):
            values=[ast.literal_eval(v) for v in row['values']]
            setattr(test_class,f'test_{group}_{index:04d}',bind(test,values,row['source']))

def verify_manifest(path):
    data=read_cases(path)
    for rows in data.values():
        for row in rows:
            for value in row['values']:
                ast.literal_eval(value)
    return sum(len(rows) for rows in data.values())
