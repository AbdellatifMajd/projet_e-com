<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     */
    public function up(): void
    {
        Schema::create('product3ds', function (Blueprint $table) {
            $table->id();
            // Product associated with the 3d model
            $table->foreignId('product_id')->unique()->constrained('products')->cascadeOnDelete();
            // product 3d status
            $table->enum('status', [
                'pending', 
                'processing', 
                'done', 
                'failed'
            ])->default('pending');

            // pipeline progress 
            $table->unsignedTinyInteger('progress')->default(0);

            // paths - urls of uploaded photos
            $table->json('url_photos')->nullable();

            // Final GLB model URL
            $table->string('url_glb')->nullable();

            // Error information if the pipeline fails
            $table->text('error_message')->nullable();
            $table->timestamps();
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::dropIfExists('product3ds');
    }
};
