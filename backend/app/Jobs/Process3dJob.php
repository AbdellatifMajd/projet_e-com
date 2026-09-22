<?php

namespace App\Jobs;

use App\Models\Product3D;
use App\Services\Product3dService;
use Illuminate\Bus\Queueable;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Bus\Dispatchable;
use Illuminate\Queue\InteractsWithQueue;
use Illuminate\Queue\SerializesModels;

class Process3dJob implements ShouldQueue
{
    use Dispatchable, InteractsWithQueue, Queueable, SerializesModels;

    /**
     * Create a new job instance.
     */
    public int $tries = 3;
    public int $timeout = 300;

    public function __construct(public int $product3dId){}

    /**
     * Execute the job.
     */
    public function handle(Product3dService $product3dService): void
    {
        //
        $product3d = Product3D::findOrFail($this->product3dId);
        $product3dService->process($product3d);
    }
}
