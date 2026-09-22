<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

class Product3D extends Model
{
    use HasFactory;

    protected $table = 'product3ds';
    
    protected $fillable = [
        'product_id',
        'status', 
        'progress', 
        'url_photos', 
        'url_glb',
        'error_message',
    ];

    protected $casts = [
        'url_photos' => 'array',
        'progress' => 'integer'
    ];

    public function product(): BelongsTo{
        return $this->belongsTo(Product::class);
    }
}
