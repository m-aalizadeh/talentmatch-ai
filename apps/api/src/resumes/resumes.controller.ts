import {
  Controller,
  Post,
  Request,
  UploadedFile,
  UseGuards,
  UseInterceptors,
  BadRequestException,
  Param,
  Get,
  Delete,
  Query,
  DefaultValuePipe,
  ParseIntPipe,
} from '@nestjs/common';
import { diskStorage } from 'multer';
import { randomUUID } from 'node:crypto';
import { mkdir } from 'node:fs/promises';
import { extname, resolve } from 'node:path';
import { ResumesService } from './resumes.service';
import { FileInterceptor } from '@nestjs/platform-express';
import { JwtAuthGuard } from '../auth/guards/jwt-auth.guards';

interface AuthenticatedRequest {
  user: {
    userId: string;
    email: string;
  };
}

@Controller('resumes')
@UseGuards(JwtAuthGuard)
export class ResumesController {
  constructor(private readonly resumesService: ResumesService) {}

  @Post('upload')
  @UseInterceptors(
    FileInterceptor('file', {
      storage: diskStorage({
        destination: (_req, _file, callback) => {
          const uploadPath = resolve(process.cwd(), 'storage', 'resumes');
          mkdir(uploadPath, { recursive: true })
            .then(() => callback(null, uploadPath))
            .catch((error: Error) => callback(error, uploadPath));
        },
        filename: (_req, file, callback) => {
          const extension = extname(file.originalname).toLowerCase();
          callback(null, `${randomUUID()}${extension}`);
        },
      }),
      limits: {
        fileSize: 5 * 1024 * 1024,
      },
      fileFilter: (_req, file, callback) => {
        const extension = extname(file.originalname).toLowerCase();
        const allowedTypes = [
          {
            extension: '.pdf',
            mimeType: 'application/pdf',
          },
          {
            extension: '.docx',
            mimeType:
              'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
          },
        ];
        const isAllowed = allowedTypes.some(
          (type) =>
            type.extension === extension && type.mimeType === file.mimetype,
        );
        if (!isAllowed) {
          return callback(
            new BadRequestException('Only PDF and DOCX files are allowed!'),
            false,
          );
        }
        callback(null, true);
      },
    }),
  )
  uploadResume(
    @UploadedFile()
    file: Express.Multer.File,
    @Request() req: AuthenticatedRequest,
  ) {
    return this.resumesService.upload(file, req.user.userId);
  }

  @Get(':id/download')
  async download(
    @Param('id') id: string,
    @Request() req: AuthenticatedRequest,
  ) {
    return this.resumesService.getDownloadUrl(id, req.user.userId);
  }

  @Delete(':id')
  async delete(@Param('id') id: string, @Request() req: AuthenticatedRequest) {
    return this.resumesService.delete(id, req.user.userId);
  }

  @Get()
  async getAll(
    @Request() req: AuthenticatedRequest,
    @Query('page', new DefaultValuePipe(1), ParseIntPipe) page: number,
    @Query('limit', new DefaultValuePipe(10), ParseIntPipe) limit: number,
  ) {
    return this.resumesService.getAll(req.user.userId, page, limit);
  }

  @Post(':id/retry')
  retry(@Param('id') resumeId: string, @Request() req: AuthenticatedRequest) {
    return this.resumesService.retry(resumeId, req.user.userId);
  }

  @Get(':id/analyze')
  analyze(@Param('id') resumeId: string, @Request() req: AuthenticatedRequest) {
    return this.resumesService.analyze(resumeId, req.user.userId);
  }
}
