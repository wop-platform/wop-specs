<?php

declare(strict_types=1);

// 用法: php direct_special.php <repo-root> <phase: P|M> <out.tsv>
// 第 3.1 步：不经 JSON，直接 new WopClient(...)，serverRoot 用 X01-X07 / C18-C20。
// 每条：构造阶段抛没抛/异常全文；未抛则 execute 一次，记录抛没抛/异常全文/投递次数/投递 URL。

[$script, $repo, $phase, $out] = $argv;
require $repo . '/vendor/autoload.php';
require $repo . '/tests/ScriptedTransport.php';

use Wop\Sdk\Tests\ScriptedTransport;
use Wop\Sdk\WopClient;
use Wop\Sdk\WopConfig;

$base = json_decode((string) file_get_contents($repo . '/tests/fixtures/valid-wop-config.json'), true, 512, JSON_THROW_ON_ERROR);
$ENC = JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES;

$inputs = [
    'X01' => 'https:/user:pw@host',
    'X02' => 'https:///user:pw@host',
    'X03' => 'http:/u:p@host?x=1',
    'X04' => 'https:u:p@host',
    'X05' => 'https://user:pw@',
    'X06' => 'https://u:p@[::1/gateway',
    'X07' => 'https://u:p@gw example.com/gateway',
    'C18' => 'https://@',
    'C19' => 'https://:@',
    'C20' => 'https://u:p@',
];

$fh = fopen($out, 'w');
fwrite($fh, implode("\t", [
    'phase', 'id', 'input', 'construct_thrown', 'construct_class', 'construct_msg',
    'exec_thrown', 'exec_class', 'exec_msg', 'deliveries', 'delivered_urls',
]) . "\n");

foreach ($inputs as $id => $input) {
    $cThrown = 'NO';
    $cClass = '';
    $cMsg = '';
    try {
        $t = new ScriptedTransport(['ok']);
        $client = new WopClient(
            new WopConfig($base['appKey'], $base['suite'], $base['merchantPrivateKey'], $base['platformPublicKey']),
            $t,
            $input,
            [],
            0,
        );
    } catch (Throwable $e) {
        $cThrown = 'YES';
        $cClass = get_class($e);
        $cMsg = $e->getMessage();
        $client = null;
        $t = null;
    }

    $eThrown = '';
    $eClass = '';
    $eMsg = '';
    $deliveries = '';
    $urls = '';
    if ($client !== null) {
        try {
            $client->execute('POST', '/v1/order', '{"a":1}');
            $eThrown = 'NO';
        } catch (Throwable $e) {
            $eThrown = 'YES';
            $eClass = get_class($e);
            $eMsg = $e->getMessage();
        }
        $deliveries = (string) count($t->urls);
        $urls = json_encode($t->urls, $ENC);
    }

    fwrite($fh, implode("\t", [
        $phase, $id, json_encode($input, $ENC),
        $cThrown, $cClass, json_encode($cMsg, $ENC),
        $eThrown, $eClass, json_encode($eMsg, $ENC),
        $deliveries, $urls,
    ]) . "\n");
}
fclose($fh);
echo "done phase=$phase n=" . count($inputs) . "\n";
