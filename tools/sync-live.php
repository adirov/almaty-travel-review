<?php
// Auto-deploy for almaty-travel.kz: copies the public GitHub branch `live-site` into this folder.
// Pull-only: it takes no input (only an optional ?want=<sha> to wait for), so calling it can only bring the site in line with what is already
// public on GitHub. The CMS workflow calls it after each live-site build; each call works about 20 s
// and says how many files remain, so the caller repeats it until "done".
// Installed by hand once (Plesk File Manager), outside the build: tools/ never reaches the server.
@set_time_limit(60); @ini_set('memory_limit', '256M'); ignore_user_abort(true);
header('Content-Type: application/json; charset=utf-8');
header('X-Robots-Tag: noindex');

$REPO = 'adirov/almaty-travel-review';
$BRANCH = 'live-site';
$INITIAL = '__INITIAL_SHA__';           // live-site commit that was on the server when this was installed
$DOC = __DIR__;
$STATE = $DOC . '/_sync-state.php';     // .php so nginx never serves it as a file; starts with exit
$PROTECT = array('lead-config.php', basename(__FILE__), '_sync-state.php', '.user.ini');
$started = microtime(true);

function out($a) { echo json_encode($a); exit; }
function http_get($url, $accept) {
    $ch = curl_init($url);
    curl_setopt_array($ch, array(CURLOPT_RETURNTRANSFER => true, CURLOPT_FOLLOWLOCATION => true, CURLOPT_TIMEOUT => 25,
        CURLOPT_USERAGENT => 'almaty-travel-sync', CURLOPT_HTTPHEADER => array('Accept: ' . $accept)));
    $body = curl_exec($ch); $code = curl_getinfo($ch, CURLINFO_HTTP_CODE); curl_close($ch);
    return array($code, $body);
}
function load_state($f, $initial) {
    if (!file_exists($f)) return array('deployed' => $initial, 'target' => '', 'todo' => array(), 'del' => array());
    $s = file_get_contents($f); $s = substr($s, strpos($s, "\n") + 1);
    return json_decode($s, true);
}
function save_state($f, $st) { file_put_contents($f . '.tmp', "<?php exit; ?>\n" . json_encode($st)); rename($f . '.tmp', $f); }
function tree($repo, $sha) {
    list($c, $b) = http_get("https://api.github.com/repos/$repo/git/trees/$sha?recursive=1", 'application/vnd.github+json');
    if ($c != 200) return null;
    $j = json_decode($b, true); if (!$j || !empty($j['truncated'])) return null;
    $m = array(); foreach ($j['tree'] as $e) if ($e['type'] === 'blob') $m[$e['path']] = $e['sha'];
    return $m;
}
function safe_path($p, $protect) {
    if ($p === '' || strpos($p, "\0") !== false || $p[0] === '/' || strpos($p, '\\') !== false) return false;
    foreach (explode('/', $p) as $part) if ($part === '' || $part === '.' || $part === '..') return false;
    return !in_array($p, $protect, true);
}
function blob_sha($data) { return sha1('blob ' . strlen($data) . "\0" . $data); }

$st = load_state($STATE, $INITIAL);
if (!$st) out(array('status' => 'error', 'error' => 'bad state file'));

// 1. Nothing in progress: is there a newer live-site build?
if (!$st['todo'] && !$st['del']) {
    list($c, $head) = http_get("https://api.github.com/repos/$REPO/commits/$BRANCH", 'application/vnd.github.sha');
    $head = trim($head);
    if ($c != 200 || !preg_match('/^[0-9a-f]{40}$/', $head)) out(array('status' => 'error', 'error' => "github head http $c"));
    // ?want=<sha>: the caller just pushed that build; if GitHub does not show it yet, say so instead of "done"
    if (isset($_GET['want']) && preg_match('/^[0-9a-f]{40}$/', $_GET['want']) && $_GET['want'] !== $head)
        out(array('status' => 'wait', 'head' => $head));
    if ($head === $st['deployed']) out(array('status' => 'done', 'deployed' => $head, 'changed' => 0));
    $old = tree($REPO, $st['deployed']); $new = tree($REPO, $head);
    if ($old === null || $new === null) out(array('status' => 'error', 'error' => 'github tree'));
    $todo = array(); $del = array();
    foreach ($new as $p => $sha) if ((!isset($old[$p]) || $old[$p] !== $sha) && safe_path($p, $PROTECT)) $todo[$p] = $sha;
    foreach ($old as $p => $sha) if (!isset($new[$p]) && safe_path($p, $PROTECT)) $del[] = $p;
    $st['target'] = $head; $st['todo'] = $todo; $st['del'] = $del;
    save_state($STATE, $st);
}

// 2. Copy changed files, checking each one against its git hash before it replaces the old file.
$done = 0; $errors = array();
foreach ($st['todo'] as $p => $sha) {
    if (microtime(true) - $started > 20) break;
    $url = "https://raw.githubusercontent.com/$REPO/" . $st['target'] . '/' . implode('/', array_map('rawurlencode', explode('/', $p)));
    list($c, $data) = http_get($url, '*/*');
    if ($c != 200 || blob_sha($data) !== $sha) { $errors[] = "$p http $c"; if (count($errors) >= 5) break; continue; }
    $to = "$DOC/$p"; $dir = dirname($to);
    if (!is_dir($dir)) @mkdir($dir, 0755, true);
    if (file_put_contents("$to.sync-tmp", $data) === strlen($data) && rename("$to.sync-tmp", $to)) { unset($st['todo'][$p]); $done++; }
    else { @unlink("$to.sync-tmp"); $errors[] = "$p write"; }
}
// 3. All copied: remove files that left the build, then mark the build as deployed.
if (!$st['todo']) {
    foreach ($st['del'] as $p) {
        $f = "$DOC/$p"; if (is_file($f)) @unlink($f);
        $d = dirname($f);
        while ($d !== $DOC && strpos($d, $DOC . '/') === 0 && is_dir($d) && count(scandir($d)) === 2) { @rmdir($d); $d = dirname($d); }
    }
    $st['del'] = array(); $st['deployed'] = $st['target'];
}
save_state($STATE, $st);
out(array('status' => $st['todo'] ? 'partial' : 'done', 'deployed' => $st['deployed'], 'copied' => $done,
          'remaining' => count($st['todo']), 'errors' => $errors));
