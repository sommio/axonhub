"""Check literal command names without running scripts or consulting the host PATH."""

import sys
from pathlib import Path

import tree_sitter_bash
from tree_sitter import Language, Parser

PARSER = Parser(Language(tree_sitter_bash.language()))

# Bash builtins and common Linux utilities, not everything on a hosted runner.
BASE = set("""
. : alias bg bind break builtin caller cd command compgen complete compopt continue
coproc declare dirs disown echo enable eval exec exit export false fc fg getopts
hash help history jobs kill let local logout mapfile popd printf pushd pwd read
readarray readonly return set shift shopt source suspend test times trap true type
typeset ulimit umask unalias unset wait
awk basename bash cat chgrp chmod chown cksum cmp comm cp cut date dd df diff
dirname du env expr file find getent grep gzip gunzip head hostname id install
join ln ls mkdir mktemp mv nice nohup od paste pathchk pgrep pkill ps readlink
realpath rm rmdir sed seq sh sha256sum sleep sort split stat tail tar tee time
timeout touch tr uname uniq wc whoami xargs yes
""".split())

# Keep project tools and platform-specific dependencies local to their consumers.
TOOLS = {
    'deploy/helm/install.sh': 'helm kubectl',
    'deploy/install.sh': 'curl jq unzip',
    'deploy/setup.sh': 'sudo systemctl launchctl',
    'deploy/start.sh': 'netstat ss sudo',
    'deploy/upgrade.sh': 'curl jq unzip',
    'frontend/src/locales/check_translation_keys.sh': 'jq',
    'frontend/src/locales/check_translations.sh': 'jq',
    'frontend/src/locales/cleanup_common_columns.sh': 'jq',
    'scripts/cdc/run.sh': 'docker',
    'scripts/cdc/testdata/bench.sh': 'git go',
    'scripts/cleanup-sqlite.sh': 'sqlite3',
    'scripts/e2e/e2e-backend.sh': 'curl docker go',
    'scripts/e2e/e2e-test.sh': 'pnpm',
    'scripts/lint/check-privacy-allow.sh': 'rg',
    'scripts/migration/migration-test-all.sh': 'git',
    'scripts/migration/migration-test.sh': 'curl docker go jq unzip',
    'scripts/utils/filter-load-balance-logs.sh': 'jq',
    'scripts/verify-go-sse-dependency.sh': 'go',
}


def walk(node):
    yield node
    for child in node.named_children:
        yield from walk(child)


def check(source, allowed, line=1):
    root = PARSER.parse(source).root_node
    if root.has_error:
        yield line, 'cannot parse Bash source'
        return
    functions = {n.child_by_field_name('name').text.decode() for n in walk(root)
                 if n.type == 'function_definition'}
    allowed = allowed | functions
    for node in walk(root):
        if node.type != 'command':
            continue
        row = line + node.start_point.row
        name = node.child_by_field_name('name').text.decode().strip("'\"")
        args = [a.text.decode() for a in node.children_by_field_name('argument')]
        while name in ('command', 'exec', 'env', 'nohup', 'sudo', 'time', 'builtin') and args:
            if name == 'command' and args[0] in ('-v', '-V'):
                break
            if name not in allowed:
                yield row, name
            option = args.pop(0)
            if option == '-u' and args:
                args.pop(0)
            if not option.startswith('-') and '=' not in option:
                name = option.strip("'\"")
        if name == 'trap' or (name in ('bash', 'sh') and args[:1] == ['-c']):
            if args and args[0] in ('--', '-c'):
                args.pop(0)
            if args and args[0] not in ('-', '-p', '-l', "''", '""'):
                body = args[0]
                if body.startswith(("'", '"')):
                    body = body[1:-1]
                yield from check(body.encode(), allowed, row)
        if '$' in name or name.startswith(('./', '../')):
            continue  # Runtime-selected binaries and repository scripts do not use PATH.
        if name.rsplit('/', 1)[-1] not in allowed:
            yield row, name


if __name__ == '__main__':
    failed = False
    for filename in sys.argv[1:]:
        path = Path(filename)
        allowed = BASE.union(TOOLS.get(str(path), '').split())
        for line, problem in check(path.read_bytes(), allowed):
            print(f'{path}:{line}: shell portability: {problem}. Use a standard Linux command or declare a required tool in TOOLS.')
            failed = True
    sys.exit(failed)
