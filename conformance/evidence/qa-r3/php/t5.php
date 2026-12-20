<?php

declare(strict_types=1);

// 用法: php t5.php <repo-root> <phase: P|M> <out.tsv>
// T5 备用网关下标 + 3.2 四种备用网关配置（JSON 路径）。
[$script, $repo, $phase, $out] = $argv;
require $repo . '/vendor/autoload.php';

use Wop\Sdk\Config\WopConfigLoader;

$base = json_decode((string) file_get_contents($repo . '/tests/fixtures/valid-wop-config.json'), true, 512, JSON_THROW_ON_ERROR);
$ENC = JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES;
$tmpdir = sys_get_temp_dir() . '/wop-t5-' . bin2hex(random_bytes(4));
mkdir($tmpdir);

$cases = [
    // T5 三种
    'T5-first-invalid' => ['https://b1.example.com:abc/gateway', 'https://b2.example.com/gateway'],
    'T5-second-invalid' => ['https://b1.example.com/gateway', 'https://b2.example.com:abc/gateway'],
    'T5-type-error' => ['https://b1.example.com/gateway', 123],
    // 3.2 四种
    'B-first-userinfo' => ['https://u:p@b1.example.com/gateway', 'https://b2.example.com/gateway'],
    'B-second-userinfo' => ['https://b1.example.com/gateway', 'https://u:p@b2.example.com/gateway'],
    'B-first-nonhttps' => ['http://b1.example.com/gateway', 'https://b2.example.com/gateway'],
    'B-first-invalid-url' => ['https://b1.example.com:abc/gateway', 'https://b2.example.com/gateway'],
];

$fh = fopen($out, 'w');
fwrite($fh, implode("\t", ['phase', 'case', 'backup_server_roots', 'status', 'message']) . "\n");
foreach ($cases as $name => $backups) {
    $c = $base;
    $c['backupServerRoots'] = $backups;
    $file = $tmpdir . '/' . $name . '.json';
    file_put_contents($file, json_encode($c, $ENC));
    try {
        $cfg = WopConfigLoader::load($file);
        $status = 'accept';
        $msg = json_encode($cfg->backupServerRoots, $ENC);
    } catch (Throwable $e) {
        $status = $e instanceof \Wop\Sdk\WopException ? 'reject' : 'error';
        $msg = $e->getMessage();
    }
    unlink($file);
    fwrite($fh, implode("\t", [$phase, $name, json_encode($backups, $ENC), $status, $msg]) . "\n");
}
fclose($fh);
rmdir($tmpdir);
echo "done t5 phase=$phase\n";
