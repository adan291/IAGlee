package com.example

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import com.example.data.drive.DriveApi
import com.example.data.drive.DriveException
import com.example.data.drive.DriveRestClient
import com.example.data.drive.DriveUploader
import com.example.data.local.MediaItemEntity
import com.example.data.local.MediaKind
import com.example.data.local.MediaStatus
import com.example.data.local.SwipeFolioDatabase
import com.example.data.repository.SwipeFolioRepository
import com.example.data.storage.MediaStorageHelper
import com.example.data.storage.PreferencesManager
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.ByteArrayInputStream
import java.io.IOException
import java.io.InputStream

/** Drive simulado en memoria. */
class FakeDriveApi : DriveApi {
    val folders = mutableMapOf<String, Pair<String, String?>>() // role -> (id, parent)
    val files = mutableMapOf<String, String>()                  // key -> id
    val uploads = mutableListOf<Triple<String, String, ByteArray>>() // (name, parent, bytes)
    var failNames = setOf<String>()
    var authErrorOnUpload = false
    var uploadDelayMs = 0L
    private var inFlight = 0
    var maxInFlight = 0
    private var counter = 0

    override suspend fun findFolderByRole(token: String, role: String) = folders[role]?.first
    override suspend fun createFolder(token: String, name: String, parentId: String?, role: String): String {
        val id = "folder${++counter}"
        folders[role] = id to parentId
        return id
    }
    override suspend fun findFileByKey(token: String, key: String) = files[key]
    override suspend fun uploadFile(
        token: String, parentId: String, name: String, mimeType: String, sizeBytes: Long,
        createdTimeMs: Long?, key: String, open: () -> InputStream?
    ): String {
        if (authErrorOnUpload) throw DriveException(401, "token caducado")
        if (name in failNames) throw IOException("red caída")
        inFlight++
        maxInFlight = maxOf(maxInFlight, inFlight)
        if (uploadDelayMs > 0) kotlinx.coroutines.delay(uploadDelayMs)
        inFlight--
        val bytes = open()!!.use { it.readBytes() }
        assertEquals(sizeBytes, bytes.size.toLong())
        uploads += Triple(name, parentId, bytes)
        val id = "file${++counter}"
        files[key] = id
        return id
    }
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class DriveTest {

    private lateinit var context: Context
    private lateinit var db: SwipeFolioDatabase
    private lateinit var repository: SwipeFolioRepository
    private lateinit var drive: FakeDriveApi
    private val contents = mutableMapOf<String, ByteArray>()

    @Before
    fun setup() {
        context = ApplicationProvider.getApplicationContext()
        db = Room.inMemoryDatabaseBuilder(context, SwipeFolioDatabase::class.java).allowMainThreadQueries().build()
        repository = SwipeFolioRepository(db.dao(), MediaStorageHelper(context), PreferencesManager(context), FakeGalleryStore())
        drive = FakeDriveApi()
    }

    @After
    fun tearDown() = db.close()

    private fun uploader() = DriveUploader(
        dao = db.dao(),
        drive = drive,
        opener = { item -> contents[item.sourceUri]?.let { ByteArrayInputStream(it) } },
        cacheDir = context.cacheDir
    )

    private suspend fun saveToDrive(name: String, bytes: ByteArray, declaredSize: Long = bytes.size.toLong()): Long {
        val uri = "content://media/external/images/media/$name"
        contents[uri] = bytes
        val id = db.dao().insertMediaItem(
            MediaItemEntity(
                sourceUri = uri, displayName = name, mimeType = "image/jpeg", mediaKind = MediaKind.IMAGE,
                sizeBytes = declaredSize, sourceLabel = "Galería", isMediaStore = true, status = MediaStatus.QUEUED
            )
        )
        repository.likeItemToFolder(db.dao().getMediaItemById(id)!!, repository.ensureDriveFolder())
        return id
    }

    @Test
    fun `la carpeta Drive se crea una sola vez`() = runBlocking {
        val first = repository.ensureDriveFolder()
        assertEquals(first, repository.ensureDriveFolder())
        assertTrue(db.dao().getFolderById(first)!!.isDriveSync)
    }

    @Test
    fun `sube lo pendiente a AIGlee-Entrada y lo marca como subido`() = runBlocking {
        val id = saveToDrive("a.jpg", byteArrayOf(1, 2, 3))
        assertEquals(1, repository.pendingDriveUploads.first().size)

        val result = uploader().uploadPending("tok")
        assertEquals(1, result.uploaded)
        val inbox = drive.folders["inbox"]!!
        assertEquals(drive.folders["root"]!!.first, inbox.second) // Entrada dentro de AIGlee
        assertEquals(inbox.first, drive.uploads.single().second)
        assertTrue(db.dao().getMediaItemById(id)!!.driveFileId != null)
        assertEquals(0, repository.pendingDriveUploads.first().size)

        // Segunda pasada: reutiliza la bandeja y no sube nada
        assertEquals(0, uploader().uploadPending("tok").uploaded)
        assertEquals(2, drive.folders.size)
    }

    @Test
    fun `no duplica si la subida anterior se completo pero no se marco`() = runBlocking {
        val id = saveToDrive("a.jpg", byteArrayOf(1))
        val item = db.dao().getMediaItemById(id)!!
        drive.files[item.driveKey] = "ya-subido"

        uploader().uploadPending("tok")
        assertTrue(drive.uploads.isEmpty())
        assertEquals("ya-subido", db.dao().getMediaItemById(id)!!.driveFileId)
    }

    @Test
    fun `un fallo no detiene el resto y el fallido queda pendiente`() = runBlocking {
        saveToDrive("a.jpg", byteArrayOf(1))
        saveToDrive("b.jpg", byteArrayOf(2))
        drive.failNames = setOf("a.jpg")

        val result = uploader().uploadPending("tok")
        assertEquals(1, result.uploaded)
        assertEquals(1, result.failed)
        assertEquals(listOf("a.jpg"), repository.pendingDriveUploads.first().map { it.displayName })
    }

    @Test
    fun `token caducado para y lo indica`() = runBlocking {
        saveToDrive("a.jpg", byteArrayOf(1))
        drive.authErrorOnUpload = true
        val result = uploader().uploadPending("tok")
        assertTrue(result.authError)
        assertEquals(0, result.uploaded)
    }

    @Test
    fun `tamano desconocido usa copia temporal con el tamano real`() = runBlocking {
        saveToDrive("a.jpg", byteArrayOf(1, 2, 3, 4, 5), declaredSize = 0)
        assertEquals(1, uploader().uploadPending("tok").uploaded)
        assertEquals(5, drive.uploads.single().third.size)
    }

    @Test
    fun `sube varias a la vez sin pasar del limite`() = runBlocking {
        repeat(7) { saveToDrive("f$it.jpg", byteArrayOf(it.toByte())) }
        drive.uploadDelayMs = 50
        val progress = mutableListOf<Int>()

        val result = uploader().uploadPending("tok") { done, _ -> progress += done }
        assertEquals(7, result.uploaded)
        assertEquals(3, drive.maxInFlight)
        assertEquals((1..7).toList(), progress) // progreso ordenado y sin saltos
        assertEquals(0, repository.pendingDriveUploads.first().size)
    }

    @Test
    fun `reanudar tras un corte solo sube lo que falta`() = runBlocking {
        saveToDrive("a.jpg", byteArrayOf(1))
        saveToDrive("b.jpg", byteArrayOf(2))
        drive.failNames = setOf("b.jpg")
        uploader().uploadPending("tok")

        drive.failNames = emptySet()
        val retry = uploader().uploadPending("tok")
        assertEquals(1, retry.uploaded)
        assertEquals(listOf("a.jpg", "b.jpg"), drive.uploads.map { it.first })
    }

    @Test
    fun `lo guardado en Drive no se reubica tambien en la galeria`() = runBlocking {
        saveToDrive("a.jpg", byteArrayOf(1))
        assertEquals(1, repository.pendingDriveUploads.first().size)
        assertEquals(0, repository.pendingGalleryMoves.first().size)
    }

    @Test
    fun `tema guardado desconocido vuelve a automatico`() {
        assertEquals(com.example.ui.theme.AppTheme.ROSE, com.example.ui.theme.AppTheme.fromKey("ROSE"))
        assertEquals(com.example.ui.theme.AppTheme.SYSTEM, com.example.ui.theme.AppTheme.fromKey("BORRADO"))
        assertEquals(com.example.ui.theme.AppTheme.SYSTEM, com.example.ui.theme.AppTheme.fromKey(null))
    }

    @Test
    fun `solo se sube lo de la carpeta Drive`() = runBlocking {
        val favId = repository.ensureStarterFolders()
        val id = db.dao().insertMediaItem(
            MediaItemEntity(sourceUri = "content://x/9", displayName = "x.jpg", mimeType = "image/jpeg",
                mediaKind = MediaKind.IMAGE, sizeBytes = 1, sourceLabel = "Galería", isMediaStore = true)
        )
        repository.likeItemToFolder(db.dao().getMediaItemById(id)!!, favId)
        assertEquals(0, repository.pendingDriveUploads.first().size)
    }
}

/** Cliente REST contra un servidor HTTP simulado: peticiones reales a la API de Drive v3. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class DriveRestClientTest {

    private lateinit var server: MockWebServer
    private lateinit var client: DriveRestClient

    @Before
    fun setup() {
        server = MockWebServer().apply { start() }
        client = DriveRestClient(OkHttpClient(), server.url("/"))
    }

    @After
    fun tearDown() = server.shutdown()

    @Test
    fun `busca la bandeja por propiedad con token`() = runBlocking {
        server.enqueue(MockResponse().setBody("""{"files":[{"id":"inbox1"}]}"""))
        assertEquals("inbox1", client.findFolderByRole("tok", "inbox"))
        val req = server.takeRequest()
        assertEquals("Bearer tok", req.getHeader("Authorization"))
        val q = req.requestUrl!!.queryParameter("q")!!
        assertTrue(q.contains("properties has { key='aiglee_role' and value='inbox' }"))
        assertTrue(q.contains("trashed = false"))
    }

    @Test
    fun `sin resultados devuelve null`() = runBlocking {
        server.enqueue(MockResponse().setBody("""{"files":[]}"""))
        assertNull(client.findFileByKey("tok", "1-2"))
    }

    @Test
    fun `crea carpeta con rol y padre`() = runBlocking {
        server.enqueue(MockResponse().setBody("""{"id":"f1"}"""))
        assertEquals("f1", client.createFolder("tok", "Entrada", "root1", "inbox"))
        val body = JSONObject(server.takeRequest().body.readUtf8())
        assertEquals("application/vnd.google-apps.folder", body.getString("mimeType"))
        assertEquals("inbox", body.getJSONObject("properties").getString("aiglee_role"))
        assertEquals("root1", body.getJSONArray("parents").getString(0))
    }

    @Test
    fun `subida reanudable en dos pasos con metadatos y contenido`() = runBlocking {
        server.enqueue(MockResponse().setHeader("Location", server.url("/upload/session/abc").toString()))
        server.enqueue(MockResponse().setBody("""{"id":"file1"}"""))

        val id = client.uploadFile(
            token = "tok", parentId = "inbox1", name = "IMG_1.jpg", mimeType = "image/jpeg",
            sizeBytes = 3, createdTimeMs = 1_563_099_751_000L, key = "5-100",
            open = { ByteArrayInputStream(byteArrayOf(7, 8, 9)) }
        )
        assertEquals("file1", id)

        val init = server.takeRequest()
        assertEquals("resumable", init.requestUrl!!.queryParameter("uploadType"))
        assertEquals("image/jpeg", init.getHeader("X-Upload-Content-Type"))
        assertEquals("3", init.getHeader("X-Upload-Content-Length"))
        val meta = JSONObject(init.body.readUtf8())
        assertEquals("inbox1", meta.getJSONArray("parents").getString(0))
        assertEquals("5-100", meta.getJSONObject("properties").getString("picswipe_key"))
        assertEquals("2019-07-14T10:22:31.000Z", meta.getString("createdTime"))

        val put = server.takeRequest()
        assertEquals("PUT", put.method)
        assertEquals("/upload/session/abc", put.path)
        assertTrue(put.body.readByteArray().contentEquals(byteArrayOf(7, 8, 9)))
    }

    @Test
    fun `401 se marca como error de autorizacion`() = runBlocking {
        server.enqueue(MockResponse().setResponseCode(401).setBody("""{"error":"invalid"}"""))
        val error = runCatching { client.findFolderByRole("tok", "inbox") }.exceptionOrNull()
        assertTrue(error is DriveException && error.isAuthError)
    }

    @Test
    fun `escapa comillas en la consulta`() {
        assertEquals(
            "properties has { key='k' and value='a\\'b' }",
            DriveRestClient.propertyClause("k", "a'b")
        )
    }
}
