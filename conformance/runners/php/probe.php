<?php

declare(strict_types=1);

// 用法: php probe.php <repo-root> <out.tsv> [probes-dir]
//   probes-dir 缺省为 conformance/probes/（相对本脚本位置）。
// 235 条探针（A/B/C 68 + D 18 + X 45 + Y 33 + STUZ 71）× 入口：
//   json.serverRoot / json.backup[0] / json.backup[1]   — WopConfigLoader::load
//   builder.serverRoot / builder.backup[0] / builder.backup[1] — WopSdkConfig::builder()->build()
//   direct.serverRoot / direct.backup[0] / direct.backup[1] — 绕开校验直接 new WopClient(...) 后 execute 一次
//   override.serverRoot — WopClient::execute overrides.serverRoot
// 列: 编号 / 入口 / 状态(accept|reject|error) / 消息全文(JSON串) / 归一化地址或投递URL(JSON串) / 投递次数

[$script, $repo, $out] = $argv;
require $repo . '/vendor/autoload.php';
require $repo . '/tests/ScriptedTransport.php';

use Wop\Sdk\Config\WopConfigLoader;
use Wop\Sdk\Config\WopSdkConfig;
use Wop\Sdk\Tests\ScriptedTransport;
use Wop\Sdk\WopClient;
use Wop\Sdk\WopConfig;
use Wop\Sdk\WopException;
use Wop\Sdk\WopTransportException;

$fixtures = json_decode((string) file_get_contents($repo . '/tests/fixtures/crypto-vectors.json'), true, 512, JSON_THROW_ON_ERROR);
$keys = $fixtures['keys']['rsa3072'];
$base = json_decode((string) file_get_contents($repo . '/tests/fixtures/valid-wop-config.json'), true, 512, JSON_THROW_ON_ERROR);
$ENC = JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES;
$PRIMARY = 'https://primary.example.com/gateway';
$BACKUP1 = 'https://backup1.example.com/gateway';
$BACKUP2 = 'https://backup2.example.com/gateway';

function loadProbes(string $dir): array
{
    $out = [];
    foreach (['official-A-B-C.jsonl', 'D.tsv', 'probes-X.tsv', 'probes-Y.tsv', 'probes-STUZ.tsv'] as $name) {
        $file = $dir . '/' . $name;
        foreach (file($file, FILE_IGNORE_NEW_LINES) as $line) {
            if ($line === '') {
                continue;
            }
            $tab = strpos($line, "\t");
            $id = substr($line, 0, $tab);
            $json = substr($line, $tab + 1);
            $out[] = [$id, json_decode($json, true, 512, JSON_THROW_ON_ERROR)];
        }
    }
    return $out;
}

$tmpdir = sys_get_temp_dir() . '/wop-probe-' . bin2hex(random_bytes(4));
mkdir($tmpdir);

/** @return array{0:string,1:string} [state, message] */
function classify(Throwable $e): array
{
    // reject = 配置类拒绝（WopException 原文）；error = 其它异常（附类名）
    return $e instanceof WopException ? ['reject', $e->getMessage()] : ['error', get_class($e) . ' | ' . $e->getMessage()];
}

function jsonConfig(string $tmpdir, string $tag, array $base, ?string $serverRoot, ?array $backups): string
{
    $c = $base;
    if ($serverRoot !== null) {
        $c['serverRoot'] = $serverRoot;
    }
    if ($backups !== null) {
        $c['backupServerRoots'] = $backups;
    }
    $file = $tmpdir . '/' . $tag . '.json';
    file_put_contents($file, json_encode($c, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
    return $file;
}

$probes = loadProbes($argv[3] ?? __DIR__ . '/../../probes');
$fh = fopen($out, 'w');
$seq = 0;

foreach ($probes as [$id, $input]) {
    $rows = [];
    $placements = [
        'serverRoot' => ['serverRoot' => $input, 'backups' => [$BACKUP1]],
        'backup[0]' => ['serverRoot' => $PRIMARY, 'backups' => [$input, $BACKUP2]],
        'backup[1]' => ['serverRoot' => $PRIMARY, 'backups' => [$BACKUP1, $input]],
    ];

    foreach ($placements as $slot => $p) {
        $slotKey = $slot === 'serverRoot' ? 'serverRoot' : ($slot === 'backup[0]' ? 0 : 1);

        // ---- json.* : WopConfigLoader::load ----
        $state = 'accept';
        $msg = '';
        $addr = '';
        $calls = 0;
        try {
            $file = jsonConfig($tmpdir, (++$seq) . '-' . $id, $base, $p['serverRoot'], $p['backups']);
            $cfg = WopConfigLoader::load($file);
            unlink($file);
            $addr = $slot === 'serverRoot' ? $cfg->serverRoot : $cfg->backupServerRoots[$slotKey];
        } catch (Throwable $e) {
            [$state, $msg] = classify($e);
        }
        $rows[] = [$id, 'json.' . $slot, $state, $msg, $addr, $calls];

        // ---- builder.* : WopSdkConfig::builder()->build() ----
        $state = 'accept';
        $msg = '';
        $addr = '';
        $calls = 0;
        try {
            $cfg = WopSdkConfig::builder()
                ->appKey($base['appKey'])
                ->suite($base['suite'])
                ->merchantPrivateKey($base['merchantPrivateKey'])
                ->platformPublicKey($base['platformPublicKey'])
                ->serverRoot($p['serverRoot'])
                ->backupServerRoots($p['backups'])
                ->expiredSeconds($base['expiredSeconds'])
                ->build();
            $addr = $slot === 'serverRoot' ? $cfg->serverRoot : $cfg->backupServerRoots[$slotKey];
        } catch (Throwable $e) {
            [$state, $msg] = classify($e);
        }
        $rows[] = [$id, 'builder.' . $slot, $state, $msg, $addr, $calls];

        // ---- direct.* : 直接 new WopClient(...) 后首次 execute（ScriptedTransport 记投递） ----
        $paths = ['serverRoot' => $input, 'backup[0]' => $PRIMARY, 'backup[1]' => $PRIMARY];
        $backups = ['serverRoot' => [], 'backup[0]' => [$input], 'backup[1]' => [$BACKUP1, $input]];
        $state = 'accept';
        $msg = '';
        $addr = '';
        $calls = 0;
        $urls = [];
        try {
            $script = $slot === 'serverRoot'
                ? ['ok']
                : [new WopTransportException('connect failed', WopTransportException::PHASE_CONNECT, 7), 'ok'];
            $t = new ScriptedTransport($script);
            $client = new WopClient(
                new WopConfig($base['appKey'], $base['suite'], $base['merchantPrivateKey'], $base['platformPublicKey']),
                $t,
                $paths[$slot],
                $backups[$slot],
                3,
            );
            $client->execute('POST', '/v1/order', '{"a":1}');
            $urls = $t->urls;
            $calls = count($urls);
            $addr = $slot === 'serverRoot' ? ($urls[0] ?? '') : ($urls[count($urls) - 1] ?? '');
        } catch (Throwable $e) {
            [$state, $msg] = classify($e);
            $addr = '';
        }
        $rows[] = [$id, 'direct.' . $slot, $state, $msg, $addr, $calls];
    }

    // ---- override.serverRoot : WopClient::execute overrides.serverRoot ----
    $state = 'accept';
    $msg = '';
    $addr = '';
    $calls = 0;
    try {
        $t = new ScriptedTransport(['ok']);
        $cfg = WopSdkConfig::builder()
            ->appKey($base['appKey'])
            ->suite($base['suite'])
            ->merchantPrivateKey($base['merchantPrivateKey'])
            ->platformPublicKey($base['platformPublicKey'])
            ->serverRoot($PRIMARY)
            ->backupServerRoots([$BACKUP1])
            ->expiredSeconds($base['expiredSeconds'])
            ->transport($t)
            ->build();
        WopClient::fromConfig($cfg)->execute('POST', '/v1/order', '{"a":1}', overrides: ['serverRoot' => $input]);
        $urls = $t->urls;
        $calls = count($urls);
        $addr = $urls[0] ?? '';
    } catch (Throwable $e) {
        [$state, $msg] = classify($e);
        $addr = '';
    }
    $rows[] = [$id, 'override.serverRoot', $state, $msg, $addr, $calls];

    foreach ($rows as [$pid, $entry, $st, $m, $a, $n]) {
        fwrite($fh, implode("\t", [
            $pid, $entry, $st,
            json_encode($m, $ENC),
            json_encode($a, $ENC),
            (string) $n,
        ]) . "\n");
    }
}

fclose($fh);
array_map('unlink', glob($tmpdir . '/*') ?: []);
rmdir($tmpdir);
echo "done probes=" . count($probes) . " rows=" . $seq . "\n";
