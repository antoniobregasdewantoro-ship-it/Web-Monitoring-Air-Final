<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;
use Carbon\Carbon;

class SensorDataSeeder extends Seeder
{
    /**
     * Run the database seeds.
     */
    public function run(): void
    {
        // 1. Kosongkan tabel agar jumlah data benar-benar tepat 500
        //    dan tidak tercampur data lama (Normal/Kritis)
        DB::table('sensors')->truncate();

        // 2. Set total data menjadi 500
        $totalData = 500;
        $dataChunk = [];
        $now = Carbon::now();

        // 3. Looping untuk membuat 500 data historis dengan kualitas air SEDANG
        for ($i = 0; $i < $totalData; $i++) {

            // Rentang nilai "Sedang" (di antara batas Normal dan Kritis)
            // pH: 5.6 - 6.4 (agak asam) atau 8.1 - 8.9 (agak basa)
            $ph = mt_rand(1, 2) == 1
                ? mt_rand(56, 64) / 10
                : mt_rand(81, 89) / 10;

            // Suhu: 21.0 - 24.9 °C (agak dingin) atau 29.1 - 32.5 °C (agak hangat)
            $suhu = mt_rand(1, 2) == 1
                ? mt_rand(210, 249) / 10
                : mt_rand(291, 325) / 10;

            // TDS: 401 - 599 ppm
            $tds = mt_rand(401, 599);

            // Kekeruhan: 26 - 54 NTU
            $kekeruhan = mt_rand(26, 54);

            $timestamp = (clone $now)->subHours($i);

            $dataChunk[] = [
                'ph'         => $ph,
                'suhu'       => $suhu,
                'tds'        => $tds,
                'kekeruhan'  => $kekeruhan,
                'created_at' => $timestamp,
                'updated_at' => $timestamp,
            ];

            // 4. Insert per 250 data agar efisien di memori database
            if (count($dataChunk) === 250) {
                DB::table('sensors')->insert($dataChunk);
                $dataChunk = [];
            }
        }

        // 5. Insert sisa data jika ada
        if (!empty($dataChunk)) {
            DB::table('sensors')->insert($dataChunk);
        }
    }
}