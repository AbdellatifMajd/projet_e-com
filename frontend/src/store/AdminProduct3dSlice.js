import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import axios from "axios";

// Ajout : transforme une URL absolue en URL relative
function toRelativeUrl(absoluteUrl) {
  if (!absoluteUrl) return absoluteUrl;
  try {
    const url = new URL(absoluteUrl);
    return url.pathname; // "http://localhost:8000/storage/..." -> "/storage/..."
  } catch {
    return absoluteUrl;
  }
}

const initialState = {
  status: "idle",
  progress: 0,
  urlGlb: null,
  productId: null,
  error: "",
};

export const uploadPhotosFor3d = createAsyncThunk(
  "admin/product3d/uploadPhotosFor3d",
  async ({ productId, photos }, { rejectWithValue }) => {
    try {
      const formData = new FormData();
      photos.forEach((file) => formData.append("photos[]", file));
      const response = await axios.post(
        `http://localhost:8000/api/admin/products/${productId}/3d`,
        formData,
      );
      return response.data;
    } catch (e) {
      return rejectWithValue(e.response.data);
    }
  },
);

export const fetchProduct3dStatus = createAsyncThunk(
  "admin/product3d/fetchProduct3dStatus",
  async ({ productId }, { rejectWithValue }) => {
    try {
      const response = await axios.get(
        `http://localhost:8000/api/admin/products/${productId}/3d/status`,
      );
      return response.data;
    } catch (error) {
      return rejectWithValue(error?.response?.data?.message);
    }
  },
);

const adminProduct3dSlice = createSlice({
  name: "adminProduct3d",
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(uploadPhotosFor3d.pending, (state) => {
        state.status = "uploading";
        state.error = "";
      })
      .addCase(uploadPhotosFor3d.fulfilled, (state) => {
        state.status = "pending";
        state.progress = 0;
      })
      .addCase(uploadPhotosFor3d.rejected, (state, action) => {
        state.status = "error";
        state.error = action.payload;
      })

      .addCase(fetchProduct3dStatus.fulfilled, (state, action) => {
        const { status, progress, url_glb } = action?.payload?.data;
        if (status) state.status = status;
        if (typeof progress === "number") state.progress = progress;
        if (url_glb) state.urlGlb = toRelativeUrl(url_glb); // <-- changement ici
      })

      .addCase(fetchProduct3dStatus.rejected, (state, action) => {
        state.error = action.payload;
      });
  },
});

export default adminProduct3dSlice.reducer;